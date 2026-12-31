"""Halloran Volt's house style, shared by the Arc 44, Relay and Meridian.

Needle hull in bare black composite, thin swept wings, one huge heat-tinted nozzle, gold foil in
the vents, red heat panels, white nose with a yellow ring, and orange handles on whatever you pull.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, STEEL, pal

INK, RED, WHITE, LINE = "#1B1A1A", "#6E1212", "#F0EFEC", "#D9B52F"
ORANGE, COMP, TITAN = pal("#C8591C", .5), pal("#232222", .42, .1), pal("#77736E", .35, .9)
PALE, LINEP, REDP = pal(WHITE, .45), pal(LINE, .5), pal(RED, .5)
# heat tint from the mouth of the nozzle to the throat
TINT = ["#5E4A30", "#8A6A3E", "#A5794A", "#9A6652", "#7D5870", "#5C5C8C", "#6D7F94", "#8C8D8C"]


# ---------------------------------------------------------------- hull
def q_below(hull, s, x):
    """q where the belly is x metres to starboard (negative: port), measured on the underside."""
    px, pz, d, _ = hull._half(s)
    half = len(px)//2
    t = float(np.interp(abs(x), px[:half+1], d[:half+1]))/2
    return t if x >= 0 else 1-t


class Skin:
    """Collects the holes in a hull, then makes the skin that has them all."""

    def __init__(self, ship, hull, reg, step=.35, around=52):
        self.ship, self.hull, self.reg = ship, hull, reg
        self.step, self.around, self.holes = step, around, []

    def cut(self, *hole):
        self.holes.append(hole)
        return hole

    def close(self, mat="paint"):
        h, k = self.hull, detail()
        s = h.lines(self.step*(1, 2.4, 6)[k], [e for c in self.holes for e in c[:2]])
        q = h.qlines(int(self.around/(1, 1.8, 3.4)[k]), [e for c in self.holes for e in c[2:]])
        self.ship.outside.join(h.skin(s, q, mat, self.reg.uv, holes=self.holes))

    # -- things that fill a hole --
    def cover(self, name, hole, group, turn, hinge, start=0.0, end=1.0, thick=.04, inner=DARK):
        """A flush door over a hole. hinge: which edge stays put, 'fore', 'aft', 'low' or 'high' q.
        turn is how far it swings; the sign that opens outwards is worked out here."""
        h = self.hull
        s0, s1, q0, q1 = hole
        a, b = {"fore": ((s1, q0), (s1, q1)), "aft": ((s0, q0), (s0, q1)),
                "low": ((s0, q0), (s1, q0)), "high": ((s0, q1), (s1, q1))}[hinge]
        a, b = np.array(h.point(*a)), np.array(h.point(*b))
        ax, mid = (b-a)/np.linalg.norm(b-a), np.array(h.point((s0+s1)/2, (q0+q1)/2))
        out = np.subtract(h.point((s0+s1)/2, (q0+q1)/2, .1), mid)
        sign = 1 if np.dot(np.cross(ax, mid-a), out) > 0 else -1
        part = self.ship.part(name, a)
        part.join(h.patch(*hole, "paint", self.reg.uv, thick=thick, inner=inner).at(*-a))
        self.ship.moves(part, group, turn=sign*turn, axis=tuple(ax), start=start, end=end)
        return part

    def well(self, hole, depth, mat="darkmetal", top=None):
        """Dark box behind a hole so you cannot see into the ship. depth in metres up from the belly."""
        h, (s0, s1, q0, q1) = self.hull, hole
        self.ship.outside.join(h.jamb(*hole, .06, DARK))
        if detail() == 2:
            return
        p = np.array([h.point(s, q, -.05) for s in (s0, s1) for q in (q0, q1)])
        lo, hi = p.min(0), p.max(0)
        hi[2] = top if top is not None else lo[2]+depth
        c, d = (lo+hi)/2, hi-lo
        m = P.box(*d, mat).flipped()
        n = [i for i, f in enumerate(m.f) if np.mean([m.v[k][2] for k in f[0]]) > -d[2]/2+1e-6]   # open below
        m.f = [m.f[i] for i in n]
        self.ship.outside.join(m, T(*c))

    def vent(self, hole, depth=.07, bars=6, mat="foil"):
        """Slot with gold foil behind thin bars."""
        h, (s0, s1, q0, q1) = self.hull, hole
        out = self.ship.outside
        out.join(h.jamb(*hole, depth, DARK))
        n = (6, 3, 2)[detail()]
        out.join(h.skin(list(np.linspace(s0, s1, n)), list(np.linspace(q0, q1, 3)), mat, None, out=-depth))
        if fine():
            for s in np.linspace(s0, s1, bars+2)[1:-1]:
                out.join(P.tube([h.point(s, q, -.012) for q in np.linspace(q0, q1, 4)], .012, "darkmetal", 6))

    def glass(self, hole, frames=(), r=.022, frame=COMP, thick=.03, cols=None):
        """Glazing flush with the skin, with a frame round it and hoops at the given s."""
        h, (s0, s1, q0, q1) = self.hull, hole
        out = self.ship.outside
        out.join(h.patch(*hole, "glass", None, thick=thick, gap=0, step=.3, inner="glass"))
        out.join(h.jamb(*hole, .09, frame))
        if detail() < 2:
            n = (14, 6, 3)[detail()]
            for s in (s0, *frames, s1):
                out.join(P.tube([h.point(s, q, 0) for q in np.linspace(q0, q1, n)], r, frame, 8))
            for q in (q0, q1, *(cols or ())):
                out.join(P.tube([h.point(s, q, 0) for s in np.linspace(s0, s1, n)], r, frame, 8))

    def porthole(self, s, z, w, h_, port, r=.02):
        """A small window. Returns its hole, to pass on to the lining as well."""
        h = self.hull
        q = sorted((h.q_at(s, z-h_/2, port), h.q_at(s, z+h_/2, port)))
        hole = self.cut(s-w/2, s+w/2, *q)
        self.glass(hole, (), r, TITAN)
        return hole


def region_for(at, hull, ppm, length):
    """Atlas space for a hull at ppm pixels a metre."""
    per = max(hull.perimeter(s) for s in np.linspace(hull.s0, hull.s1, 30))
    w, h = int(ppm*length), int(ppm*per)
    return at.region(w, h, a=(0, length), b=(0, 1))


def livery(reg, hull, seams, nose, number, title, sub, patch, tile_x, tail=0, px=100, name_at=None, name_z=None, seed_rows=None):
    """The house paint. nose: (s where white starts). patch: (s0, s1, z0, z1) white number square.
    tile_x: half width of the heat-tiled belly. tail: s up to which heat has tinted the skin."""
    L = hull.s1
    reg.fill(INK, rough=.50, metal=.05)
    rows = seed_rows or [0, .07, .16, .25, .33, .41, .5, .59, .67, .75, .84, .93, 1]
    reg.panels(seams, rows, tone=.02, rivet=False, skip=.10, wide_px=1.8, dark=1)
    for a in seams[1:-1]:                                        # a pale edge beside each seam, so black panels read
        reg.line([(a+.012*L/19, 0), (a+.012*L/19, 1)], 1, "#6A6865", alpha=.28)
        reg.rivets((a+.05*L/19, .02), (a+.05*L/19, .98), 22, 1.4, "#7A7772", .6)
    for b in rows[1:-1]:
        reg.line([(0, b), (L, b)], .8, "#5A5855", alpha=.20)
    ss = np.linspace(hull.s0, nose, 40)
    lo, hi = [q_below(hull, s, tile_x*min(1, hull.params(s)[0]/tile_x*.8)) for s in ss], []
    for a, b, q in zip(ss, ss[1:], lo):
        reg.tiles(a, 0, b, q, size_px=max(10, px*.16), color="#262422")
        reg.tiles(a, 1-q, b, 1, size_px=max(10, px*.16), color="#262422")
    if tail:                                                    # heat tint, strongest at the tail
        for k, c in enumerate(("#8A6A3E", "#7D5870", "#4C5478")):
            w = tail/3
            for j in range(10):
                reg.rect(hull.s0+w*k+w*j/10, .15, hull.s0+w*k+w*(j+1)/10, .85, c, alpha=.30*(1-(k+j/10)/3), rough=.33, metal=.4)
    # nose
    reg.rect(nose, 0, L, 1, WHITE, rough=.42, metal=0)
    ring = .011*L
    reg.rect(nose-ring, 0, nose, 1, LINE, rough=.5, metal=0)
    grey = nose+(L-nose)*.52
    reg.rect(grey, 0, grey+ring*.7, 1, "#3A3937", rough=.4, metal=.5)
    reg.seam([(nose, 0), (nose, 1)], 1.6)
    # number squares and lettering
    s0, s1, z0, z1 = patch
    sm = (s0+s1)/2
    for port in (False, True):
        a, b = sorted((hull.q_at(sm, z0, port), hull.q_at(sm, z1, port)))
        reg.rect(s0, a, s1, b, WHITE, rough=.45, metal=0)
        reg.rivets((s0+.04, a+.004), (s1-.04, a+.004), 14, 1.4, "#8C8A86", .8)
        reg.rivets((s0+.04, b-.004), (s1-.04, b-.004), 14, 1.4, "#8C8A86", .8)
        reg.text(number, sm, (a+b)/2, (b-a)*reg.h*.52, INK, turn=port)
        if name_at:
            z = name_z if name_z is not None else (z0+z1)/2
            q = hull.q_at(name_at, z, port)
            size = px*.17*L/19
            reg.text("HALLORAN VOLT", name_at, q, size, WHITE, turn=port, tracking=size*.04)
            reg.text(sub, name_at, hull.q_at(name_at, z-.0165*L, port), size*.62, "#B9B7B2", turn=port)
    reg.streaks(2, .15, nose, .85, 60, L*.03, "#8B8680", .10)


# ---------------------------------------------------------------- wings and fins
class Blade:
    """A thin wing or fin. rows: (span, leading y, trailing y, thickness) from root to tip.
    root: where span 0 sits (x, z). cant: 0 is a flat starboard wing, 90 stands upright."""

    def __init__(self, rows, root=(0, 0), cant=0.0):
        self.a, self.root, self.cant = np.asarray(rows, float), root, math.radians(cant)
        self.span = self.a[-1, 0]

    def chord(self, u):
        return tuple(float(np.interp(u, self.a[:, 0], self.a[:, k])) for k in (1, 2, 3))

    def local(self, u, c):
        le, te, _ = self.chord(u)
        return u, le+(te-le)*c

    def at(self, u, c, side=0, lift=0.0):
        """Point at span u and chord c (0 leading edge, 1 trailing). side +1 is the top or inboard face."""
        le, te, t = self.chord(u)
        half = .5*t*(min(1, (c/.25))**.55 if c < .25 else 1-.86*((c-.25)/.75)**1.4)
        n = side*(half+lift)
        ca, sa = math.cos(self.cant), math.sin(self.cant)
        return (self.root[0]+u*ca-n*sa, le+(te-le)*c, self.root[1]+u*sa+n*ca)

    def piece(self, u0, u1, c0, c1, mats=("paint", "paint"), uv=None, edge=COMP, step=.5):
        """Closed solid between two spans and two chord lines. uv(side, u, y) -> texture place."""
        k = (1, 2, 6)[detail()]
        us = sorted({u0, u1} | {float(r) for r in self.a[:, 0] if u0 < r < u1}
                    | set(np.linspace(u0, u1, max(2, round((u1-u0)/(step*k))+1)).tolist()))
        nose = [c for c in ((0, .01, .035, .08, .15, .25), (0, .03, .12, .25), (0, .25))[detail()] if c0 < c < c1]
        cs = sorted({c0, c1} | set(nose) | set(np.linspace(max(c0, .25), c1, (5, 3, 2)[detail()]).tolist() if c1 > .25 else []))
        m = Mesh()
        nu, nc = len(us), len(cs)
        for side, mat in ((1, mats[0]), (-1, mats[1])):
            v = [self.at(u, c, side) for u in us for c in cs]
            w = [uv(side, *self.local(u, c)) for u in us for c in cs] if uv and mat == "paint" else None
            f = []
            for i in range(nu-1):
                for j in range(nc-1):
                    q = (i*nc+j+1, (i+1)*nc+j+1, (i+1)*nc+j, i*nc+j)
                    f.append(q if side > 0 else q[::-1])
            m.add(v, f, mat, w, smooth=True)
        def strip(pts):
            n = len(pts)
            v = [self.at(u, c, 1) for u, c in pts]+[self.at(u, c, -1) for u, c in pts]
            m.add(v, [(j, j+1, n+j+1, n+j) for j in range(n-1)], edge)
        if c0 > 0:
            strip([(u, c0) for u in us][::-1])
        strip([(u, c1) for u in us])
        strip([(u0, c) for c in cs])
        strip([(u1, c) for c in cs][::-1])
        return m


def both(ship, make):
    """Run make(sign, flip) for each side: sign +1 starboard, -1 port; flip mirrors a mesh if needed."""
    make(1, "right", lambda m: m)
    make(-1, "left", lambda m: m.mirrored())


def control(ship, name, group, blade, sign, flip, u0, u1, c0, turn, uv, gap=.012, mats=("paint", "paint"), rest=0):
    """A hinged trailing edge. A negative turn lifts it, which is what flaps need: see art/ships/README.md."""
    pts = [np.array(blade.at(u, c0, 0)) for u in (u0, u1)]
    for p in pts:
        p[0] *= sign
    a, b = pts if sign > 0 else pts[::-1]
    part = ship.part(name, tuple(a))
    part.join(flip(blade.piece(u0+gap, u1-gap, c0+gap/2, 1, mats, uv)).at(*-a))
    ship.moves(part, group, turn=turn, axis=tuple(b-a), rest=rest)
    return part


def wing_uv(at, blade, ppm, ymin, ymax):
    """Three regions: starboard top, port top, shared underside. Drawn as seen from above, nose up."""
    S = blade.span
    w, h = int(S*ppm), int((ymax-ymin)*ppm)
    star, port, under = (at.region(w, h, a=(0, S), b=(ymin, ymax)), at.region(w, h, a=(-S, 0), b=(ymin, ymax)),
                         at.region(int(w*.5), int(h*.5), a=(0, S), b=(ymin, ymax)))
    def uv(sign):
        top = star if sign > 0 else port
        return lambda side, u, y: top.uv(sign*u, y) if side > 0 else under.uv(u, y)
    return star, port, under, uv


def fin_uv(at, blade, ppm, ymin, ymax):
    """Outer faces, one for each side, drawn upright; inner faces share one."""
    S = blade.span
    w, h = int((ymax-ymin)*ppm), int(S*ppm)
    star, port, inner = (at.region(w, h, a=(ymin, ymax), b=(0, S)), at.region(w, h, a=(-ymax, -ymin), b=(0, S)),
                         at.region(int(w*.5), int(h*.5), a=(ymin, ymax), b=(0, S)))
    def uv(sign):
        out = star if sign > 0 else port
        return lambda side, u, y: out.uv(sign*y, u) if side < 0 else inner.uv(y, u)
    return star, port, inner, uv


def paint_blade(reg, blade, map_, ribs=(), edge=.05, px=100, hinge=None, light="#5A5855"):
    """Black composite, a pale bare leading edge, seams along span lines and chord lines."""
    reg.fill(INK, rough=.42, metal=.05)
    n = 24
    us = np.linspace(0, blade.span, n)
    at = lambda u, c: map_(*blade.local(u, c))
    reg.poly([at(u, 0) for u in us]+[at(u, edge) for u in us[::-1]], "#A7A5A1", rough=.35, metal=.8)
    for u in ribs:
        reg.seam([at(u, 0), at(u, 1)], 1.8, 1)
        reg.line([at(u+.01, edge), at(u+.01, 1)], 1, light, alpha=.4)
        for c in np.linspace(edge+.02, .97, 22):
            reg.dot(*at(min(blade.span, u+.05), c), 1.4, color="#8A8781", alpha=.6, height=.6)
    for c in (.3, .55) + ((hinge,) if hinge else ()):
        reg.seam([at(u, c) for u in us], 1.6, 1)
        reg.line([at(u, c+.004) for u in us], 1, light, alpha=.35)


# ---------------------------------------------------------------- engines
def nozzle(r, length, throat=.3, n=64, hoops=7):
    """The big one. Mouth at z = 0 pointing down -Z, throat at z = +length, heat-tinted all the way."""
    k = (25, 9, 4)[detail()]
    t = np.linspace(0, 1, k)
    pr = [(r*(throat+(1-throat)*(1-q)**.58), length*q) for q in t]
    def tint(q):
        x = q*(len(TINT)-1)
        i = min(int(x), len(TINT)-2)
        a, b = (np.array([int(c[j:j+2], 16) for j in (1, 3, 5)]) for c in (TINT[i], TINT[i+1]))
        return pal("#%02X%02X%02X" % tuple(int(v) for v in a+(b-a)*(x-i)), .34, .85)
    m = P.lathe(pr, [tint((a+b)/2) for a, b in zip(t, t[1:])], n)
    m.join(P.lathe([(q*.97, z+.002) for q, z in pr], "throat", n).flipped())
    m.join(P.lathe([(r*.97, .002), (r, 0)], tint(0), n).flipped())
    m.join(P.cyl(r*throat, .02, "throat", n).at(z=length))
    if detail() < 2:
        zs, rs = [z for _, z in pr], [q for q, _ in pr]
        for q in np.linspace(.0, .86, hoops):
            z, w = length*q+length*.012, length*.012
            a = float(np.interp(z, zs, rs))
            m.join(P.lathe([(a, z-w), (a+w*1.6, z-w*.6), (a+w*1.6, z+w*.6), (a, z+w)], TITAN, n))
    if fine():                                                  # cooling tubes down the outside
        for j in range(48):
            a = 2*math.pi*j/48
            p = [((q+.004*r)*math.cos(a), (q+.004*r)*math.sin(a), z) for q, z in pr[1::4]]
            m.join(P.tube(p, r*.012, TITAN, 5))
    m.join(P.cyl(r*throat*1.45, length*.22, "darkmetal", 24, r2=r*throat*1.2).at(z=length))
    return m


AFT = rot("x", -90)                                             # turns a nozzle's fire from down to aft


def lift_engine(r, h):
    """A lift engine standing in the ship: bell mouth at z = 0, machinery to z = h."""
    m = P.bell(r, h*.42, .36, "darkmetal", 3, 28)
    if detail() < 2:
        m.join(P.cyl(r*.62, h*.26, "bare", 20, bevel=.01).at(z=h*.5))
        m.join(P.cyl(r*.42, h*.2, COPPER, 20, bevel=.01).at(z=h*.78))
    return m


def tip_pod(r, length):
    """Slim thruster pod lying along Y, for wing tips."""
    p = [(.02*r, -length*.5), (r*.7, -length*.42), (r, -length*.15), (r, length*.15), (r*.55, length*.38), (.02*r, length*.5)]
    m = P.lathe(p, COMP, 16).moved(rot("x", -90))
    if fine():
        for a in (0, 180):
            m.join(P.lathe([(r*.3, 0), (r*.55, r*.5)], "throat", 12).flipped().moved(chain(rot("y", a), T(0, 0, r*.7))))
            m.join(P.lathe([(r*.36, 0), (r*.62, r*.5)], TITAN, 12).moved(chain(rot("y", a), T(0, 0, r*.7))))
    return m


# ---------------------------------------------------------------- airstairs
def airstair(ship, skin, name, hole, floor, ground, joins, ext=.0, mirror=False, width=None, seconds=3.0, group=None):
    """Side door hinged at the floor that swings out to become a stair, with a second length that
    unfolds if the drop needs it. Works on either side. The door is the hull skin itself."""
    h, (s0, s1, q0, q1) = skin.hull, hole
    group = group or name
    sg = -1 if q0 > .5 else 1
    sm = (s0+s1)/2
    low, high = (q0, q1) if sg > 0 else (q1, q0)
    H, top = np.array(h.point(sm, low)), np.array(h.point(sm, high))
    leaf = float(np.hypot(top[0]-H[0], top[2]-H[2]))
    lean = math.degrees(math.atan2((H[0]-top[0])*sg, top[2]-H[2]))   # how far the shut door leans inboard
    drop, whole = H[2]-ground, leaf+ext
    down = math.degrees(math.asin(min(1, drop/whole)))
    turn = lean+90+down
    d = T(*-H)
    door = ship.part(name, tuple(H))
    door.join(h.patch(*hole, "paint", skin.reg.uv, thick=.05, inner="composite").moved(d))
    # local frame of the open stair: along the leaf, before it swings
    up = (top-H)/leaf
    inn = np.array([up[2]*-sg, 0, up[0]*sg])                     # towards the cabin
    wide = s1-s0
    frame = np.eye(4)
    frame[:3, 0], frame[:3, 1], frame[:3, 2] = up, np.cross(inn, up), inn
    if fine():
        n = max(3, round(leaf/.27))
        ang = rot("y", 0)
        for k in range(n):
            a = leaf*(k+.55)/n
            door.join(P.box(.2, wide-.12, .03, "grate", .004, (a, 0, .11)).moved(frame @ ang))
        for y in (-1, 1):
            door.join(P.box(leaf-.12, .035, .12, COMP, .008, (leaf/2, y*(wide/2-.05), .09)).moved(frame))
        door.join(P.handle(.3, ORANGE, .016, .07).moved(frame @ chain(T(leaf*.55, wide/2-.16, .13), rot("z", 90))))
    ship.moves(door, group, turn=turn*sg, axis="y", end=.7 if ext else 1.0)
    if ext:
        foot = ship.part(name.replace("door_", "door_step_"), tuple(top+inn*.13), parent=name)
        f2 = frame @ T(0, 0, -.13)
        foot.join(P.box(ext, wide-.1, .04, COMP, .008, (-ext/2, 0, .16)).moved(f2))
        if fine():
            n = max(2, round(ext/.27))
            for k in range(n):
                foot.join(P.box(.2, wide-.14, .02, "grate", .004, (-ext*(k+.5)/n, 0, .13)).moved(f2))
        ship.moves(foot, group, turn=-180*sg, axis=(0, 1, 0), start=.45, end=1.0)
    # what people walk on and bump into
    ship.door(name, (H[0], H[1], floor), (round(wide-.02, 3), round(min(leaf, top[2]-floor), 3)), joins, True, group, seconds)
    ship.solid((H[0], H[1], (H[2]+top[2])/2), (.12, wide, top[2]-H[2]), door=group)
    run, a = math.cos(math.radians(down)), math.sin(math.radians(down))
    c = H+np.array([sg*run, 0, -a])*whole/2-np.array([sg*a, 0, run])*.03
    ship.solid(tuple(c), (whole, wide, .06), rot("y", sg*down), "ramp", group, "open")
    ship.solid((H[0]-sg*.12, H[1], floor-.06), (.4, wide, .12), kind="floor")
    ship.entry("entry" if name == "door_entry" else "entry_"+name.replace("door_", ""), (H[0]+sg*(run*whole+.7), H[1], ground), group)
    return H, down


# ---------------------------------------------------------------- inside
def pull(at, along="x", faces=(0, -1, 0), length=.26):
    """Orange pull handle at a point, standing out along `faces`."""
    z = np.asarray(faces, float)/np.linalg.norm(faces)
    x = np.array({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[along], float)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, at
    return P.handle(length, ORANGE, .016, .06).moved(m)


def hoop(hull, s, z0, z1, inset=.14, r=.035, mat=TITAN, over=True):
    """Bare ring frame following the walls and ceiling at s, with bolt heads."""
    y = s-hull.o
    zs = np.linspace(z0, z1, 7)
    w = [rooms._hw(hull, s, z, inset+r*.8) for z in zs]
    pts = [(a, y, z) for a, z in zip(w, zs)]
    pts += [(-a, y, z) for a, z in zip(w[::-1], zs[::-1])] if over else []
    m = P.tube(pts, r, mat, 8, .05)
    if fine():
        for a, z in zip(w, zs):
            for sg in (1, -1) if over else (1,):
                m.join(P.box(.05, .05, .03, DARK, .006, (sg*a, y, z)))
    return m


def fasteners(hull, s0, s1, z, inset=.14, every=.22, sides=(1, -1)):
    """Row of exposed bolt heads along the walls."""
    m = Mesh()
    if fine():
        for s in np.arange(s0+every/2, s1, every):
            w = rooms._hw(hull, s, z, inset)
            for sg in sides:
                m.join(P.cyl(.016, .014, STEEL, 6).turned("y", -90*sg).at(sg*w, s-hull.o, z))
    return m


def cables(points, n=3, r=.014, pitch=.035, axis=(0, 0, 1), mats=(ORANGE, BLACK, BLACK, COPPER)):
    """Bundle of cables through points, side by side along axis."""
    m = Mesh()
    ax = np.asarray(axis, float)
    for k in range(n if detail() < 2 else 1):
        m.join(P.tube([tuple(np.asarray(p, float)+ax*(k-(n-1)/2)*pitch) for p in points], r, mats[k % len(mats)], 6, .08))
    return m


def tub_seat(padding=pal("#2A2928", .9)):
    """One-piece composite racing shell, facing +Y, hip point (0, 0, .36)."""
    m = Mesh()
    side = [(-.42, .12), (.34, .16), (.40, .40), (.05, .46), (-.16, .62), (-.38, 1.12), (-.52, 1.10), (-.46, .5)]
    turn = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
    for sg in (-1, 1):
        m.join(P.slab(side, sg*.255-.02, sg*.255+.02, COMP).moved(turn))
    m.join(P.box(.5, .66, .06, "composite", .01).turned("x", 4).at(0, -.06, .17))
    m.join(P.box(.5, .06, .92, "composite", .01).turned("x", 14).at(0, -.38, .66))
    m.join(P.box(.42, .5, .09, padding, .04).turned("x", 5).at(0, .02, .25))
    m.join(P.box(.40, .08, .56, padding, .035).turned("x", 14).at(0, -.27, .62))
    m.join(P.box(.26, .09, .2, padding, .04).turned("x", 14).at(0, -.405, 1.12))
    if fine():
        for sg in (-1, 1):
            m.join(P.box(.05, .012, .60, ORANGE, 0).turned("x", 14).turned("y", sg*6).at(sg*.09, -.225, .66))
            m.join(P.box(.05, .5, .03, "darkmetal", .006, (sg*.18, -.05, .02)))
            m.join(P.rod((sg*.18, .15, .03), (sg*.18, .1, .16), .018, TITAN))
            m.join(P.rod((sg*.18, -.25, .03), (sg*.18, -.3, .16), .018, TITAN))
        m.join(P.cyl(.045, .03, STEEL, 12).turned("x", -70).at(0, -.16, .52))
    return m


def panel_frame(at, faces):
    """Transform: local x along the wall, y up, z out of it. faces must be level."""
    z = np.asarray(faces, float)/np.linalg.norm(faces)
    y = np.array([0, 0, 1.0])
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, at
    return m


LABEL = {"reactor": LINE, "cooler": "#4F86A0", "shield": "#7C8C96", "long_drive": "#7D5870",
         "air_plant": "#C9D4D4", "scanner": "#4F7566", "engines": RED, "tanks": "#C79A45"}


USE = {"long_drive": "drive", "air_plant": "air"}                # the words the Tern uses


def unit(ship, use, at, faces, w=.7, h=.8, d=.36, solid=True, name=None):
    """One of the eight ship parts in an open rack, back against a wall. at: middle of the floor edge
    of its back. Each kind looks like what it is, and pulls out by its orange handles."""
    m = Mesh()
    m.join(P.box(w, h, .03, "composite", .006, (0, h/2, .015)))
    for sx in (-1, 1):
        for z in (.03, d):
            m.join(P.box(.035, h, .035, TITAN, .006, (sx*(w/2-.02), h/2, z)))
        for y in (.03, h-.03):
            m.join(P.box(.03, .03, d, TITAN, .005, (sx*(w/2-.02), y, d/2)))
    for y in (.03, h-.03):
        m.join(P.box(w, .035, .035, TITAN, .006, (0, y, d)))
    iw, ih, c = w-.14, h-.18, d*.52
    along = rot("y", 90)
    r = min(ih, d)*.40
    if use == "reactor":
        m.join(P.cyl(r, ih*.8, "foil", 24, bevel=.02).turned("x", -90).at(0, h*.14, c))
        for y in (.25, .5, .72):
            m.join(P.lathe([(r, -.02), (r+.03, -.015), (r+.03, .015), (r, .02)], TITAN, 24).turned("x", -90).at(0, h*y, c))
        m.join(P.cyl(r*.5, .06, COPPER, 16).turned("x", -90).at(0, h*.14+ih*.8, c))
    elif use == "cooler":
        for k in range(12 if fine() else 4):
            m.join(P.box(iw/18, ih*.86, d*.62, COPPER, 0, (-iw/2+iw*(k+.5)/(12 if fine() else 4), h*.5, c)))
        for y in (.25, .75):
            m.join(P.rod((-iw/2, h*y, c), (iw/2, h*y, c), .022, STEEL))
    elif use == "shield":
        for k in range(4):
            m.join(P.lathe([(r*.5, 0), (r, 0), (r, ih*.14), (r*.5, ih*.14)], COPPER if k % 2 else DARK, 24, False, False)
                   .turned("x", -90).at(0, h*.12+ih*.24*k, c))
        m.join(P.cyl(r*.45, ih, PALE, 16).turned("x", -90).at(0, h*.09, c))
    elif use == "long_drive":
        m.join(P.cyl(r*.85, iw, "bare", 24, bevel=.02).moved(chain(T(-iw/2, h*.5, c), along)))
        for k in (.15, .5, .85):
            m.join(P.lathe([(r*.85, -.03), (r*1.05, -.025), (r*1.05, .025), (r*.85, .03)], pal("#5C5C8C", .35, .85), 24)
                   .moved(chain(T(-iw/2+iw*k, h*.5, c), along)))
    elif use == "air_plant":
        for x in (-.26, .0, .26):
            m.join(P.lathe([(.02, 0), (iw*.12, .03), (iw*.12, ih*.72), (iw*.05, ih*.8), (.02, ih*.86)], PALE, 16).turned("x", -90).at(x*iw, h*.1, c))
        m.join(P.tube([(-.26*iw, h*.1+ih*.86, c), (.26*iw, h*.1+ih*.86, c)], .016, STEEL))
    elif use == "scanner":
        for k in range(4):
            m.join(P.box(iw*.94, ih*.19, d*.66, DARK, .008, (0, h*.17+ih*.235*k, c)))
            m.join(P.box(.02, .02, .01, "lightgreen", 0, (iw*.38, h*.17+ih*.235*k, c+d*.33+.004)))
    elif use == "engines":
        for y in (.3, .62):
            m.join(P.rod((-iw/2, h*y, c), (iw/2, h*y, c), .045, "bare", 14))
            for x in (-.3, 0, .3):
                m.join(P.cyl(.05, .1, REDP, 12, bevel=.008).at(x*iw, h*y, c+.03))
        m.join(P.tube([(-iw*.4, h*.3, c), (-iw*.4, h*.1, c), (iw*.4, h*.1, c), (iw*.4, h*.62, c)], .028, pal("#8A6A3E", .35, .85), 8, .08))
    elif use == "tanks":
        a = min(iw*.24, ih*.4, d*.45)
        for x in (-1, 1):
            m.join(P.lathe([(a*math.cos(t), a*math.sin(t)) for t in np.linspace(-1.5, 1.5, 11)], "foil", 20).turned("x", -90).at(x*iw*.25, h*.5, c))
        m.join(P.tube([(-iw*.25, h*.5+a, c), (-iw*.25, h-.09, c), (iw*.25, h-.09, c), (iw*.25, h*.5+a, c)], .016, STEEL, 6, .04))
    m.join(P.box(w*.5, .055, .006, pal(LABEL[use], .5), 0, (0, h-.03, d+.02)))
    F = panel_frame(at, faces)
    for sx in (-1, 1):
        m.join(P.handle(.18, ORANGE, .013, .05).moved(chain(T(sx*w*.36, h*.5, d+.018), rot("z", 90))))
    ship.inside.join(m, F)
    f = np.asarray(faces, float)/np.linalg.norm(faces)
    mid = np.asarray(at, float)+f*d/2+np.array([0, 0, h/2])
    if solid:
        size = (w, d, h) if abs(f[1]) > .5 else (d, w, h)
        ship.solid(tuple(mid), size, kind="furniture")
    ship.term(name or f"term_{use}", tuple(np.asarray(at, float)+f*(d+.02)+np.array([0, 0, h*.6])), USE.get(use, use), tuple(f))


def fuses(ship, at, faces):
    """Shelf with eight glass fuses."""
    m = P.box(.62, .22, .05, "composite", .008, (0, 0, .025))
    if fine():
        for k in range(8):
            x = -.245+.07*k
            m.join(P.cyl(.018, .11, "glassclear", 10).turned("x", -90).at(x, -.055, .075))
            m.join(P.cyl(.006, .11, COPPER, 6).turned("x", -90).at(x, -.055, .075))
            for y in (-.07, .055):
                m.join(P.cyl(.021, .018, STEEL, 10).turned("x", -90).at(x, y, .075))
    m.join(P.box(.62, .03, .012, LINEP, 0, (0, .095, .054)))
    ship.inside.join(m, panel_frame(at, faces))
    ship.term("term_fuses", at, "fuses", faces)


def lamp(ship, name, at, length=1.0, energy=1.0, reach=5.0, across=False, width=.07, color="#EEF3FF"):
    """Thin cool strip in the ceiling, with the real light for the game."""
    ship.inside.join(P.strip_light(length, width).turned("z", 90 if across else 0).at(*at))
    ship.lamp(name, (at[0], at[1], at[2]-.12), color, energy, reach)


def screen(ship, name, at, w, h, tilt=20, faces_aft=True, where="inside"):
    """A display on its own part so the interface can draw on it. Tilted back by `tilt` degrees."""
    part = ship.part(name, at, where=where)
    m = P.box(w+.04, .035, h+.04, COMP, .008, (0, .022, 0))
    v = [(-w/2, 0, -h/2), (w/2, 0, -h/2), (w/2, 0, h/2), (-w/2, 0, h/2)]
    m.add(v, [(0, 1, 2, 3)], "screen", [(0, 0), (1, 0), (1, 1), (0, 1)])
    part.join(m.turned("x", -tilt))
    ship.screen(name, part, (w, h))
    return part


def cockpit_controls(ship, x, y, floor, side=.36, throttle_side=-1):
    """Side stick, one big throttle and a few guarded switches beside a tub seat at (x, y)."""
    ins = ship.inside
    for sg in (-1, 1):
        ins.join(P.box(.16, .72, .34, "composite", .012, (x+sg*side, y+.06, floor+.33)))
        ins.join(P.box(.17, .73, .02, TITAN, .004, (x+sg*side, y+.06, floor+.51)))
    st = ship.part("stick", (x-throttle_side*side, y+.26, floor+.52), where="inside")
    st.join(P.cyl(.014, .12, STEEL, 10)).join(P.box(.04, .05, .12, BLACK, .015, (0, 0, .16))).join(P.box(.02, .02, .012, ORANGE, .003, (0, .012, .226)))
    ship.moves(st, "stick_pitch", turn=-28, axis="x", rest=.5)
    ship.moves(st, "stick_roll", turn=28, axis="y", rest=.5)
    lv = ship.part("lever_throttle", (x+throttle_side*side, y+.18, floor+.50), where="inside")
    lv.join(P.box(.02, .05, .16, TITAN, .004, (0, 0, .08))).join(P.box(.07, .06, .06, ORANGE, .015, (0, 0, .18)))
    ship.moves(lv, "lever_throttle", turn=-50, axis="x")
    if fine():
        for k in range(6):
            a = (x+throttle_side*side, y-.22+.07*k, floor+.52)
            ins.join(P.cyl(.012, .02, STEEL, 8).at(*a)).join(P.cyl(.005, .035, PALE if k % 3 else ORANGE, 6).at(a[0], a[1], a[2]+.02))
    ship.term("term_engines_start", (x+throttle_side*side, y-.05, floor+.55), "start", (0, 0, 1))



def suit_locker(ship, at, faces, w=.6, h=1.75, d=.42):
    """Open frame with a hanging pressure suit and helmet shelf."""
    m = P.box(w, h, .02, "composite", .004, (0, h/2, .01))
    for sx in (-1, 1):
        m.join(P.box(.03, h, d, COMP, .006, (sx*(w/2-.015), h/2, d/2)))
    m.join(P.box(w, .025, d, COMP, .004, (0, h-.34, d/2))).join(P.box(w, .03, d, COMP, .004, (0, h, d/2)))
    if detail() < 2:
        m.join(P.box(.40, .62, .2, PALE, .07, (0, h-.75, d*.5)))
        for sx in (-1, 1):
            m.join(P.tube([(sx*.2, h-.5, d*.5), (sx*.25, h-.8, d*.52), (sx*.22, h-1.1, d*.56)], .06, PALE, 10, .1))
            m.join(P.tube([(sx*.1, h-1.02, d*.5), (sx*.11, .14, d*.5)], .075, PALE, 10))
            m.join(P.box(.11, .1, .24, BLACK, .03, (sx*.11, .07, d*.55)))
        m.join(P.box(.41, .05, .21, REDP, .01, (0, h-.62, d*.5)))
        m.join(P.lathe([(.02, -.13), (.1, -.12), (.135, -.02), (.12, .08), (.02, .13)], PALE, 18).turned("x", -90).at(0, h-.18, d*.5))
        m.join(P.box(.17, .1, .03, "glass", .012, (0, h-.18, d*.5+.115)))
    ship.inside.join(m, panel_frame(at, faces))
    f = np.asarray(faces, float)
    mid = np.asarray(at, float)+f*d/2+np.array([0, 0, h/2])
    ship.solid(tuple(mid), (w, d, h) if abs(f[1]) > .5 else (d, w, h), kind="furniture")


def bunk(length=1.95, w=.72, blanket=pal("#7A2A20", .95)):
    """Bed along Y with its middle on the origin, top of the frame at z = 0."""
    m = P.box(w, length, .06, "composite", .01, (0, 0, -.03))
    m.join(P.box(w-.06, length-.06, .11, pal("#4A4947", .95), .03, (0, 0, .055)))
    m.join(P.box(w-.04, length*.6, .05, blanket, .02, (0, -length*.17, .12)))
    m.join(P.box(w*.62, .32, .1, pal("#CFCBC2", .95), .04, (0, length/2-.24, .14)))
    return m


def shapes(ship, hull, cuts, name="hull"):
    """Convex lumps of the outside between the given s values."""
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        ship.shape(f"{name}_{k+1}", [hull.point(s, q) for s in (a, b) for q in np.arange(0, 1, .125)])


def blade_shape(ship, blade, name):
    for sg, n in ((1, "right"), (-1, "left")):
        pts = [blade.at(u, c, s) for u in (0, blade.span*.999) for c in (0.02, .98) for s in (1, -1)]
        ship.shape(f"{name}_{n}", [(sg*p[0], p[1], p[2]) for p in pts])


def side_solids(ship, hull, s0, s1, z0, z1, inset=.14, every=1.5):
    """Wall boxes down both sides, for rooms not made with rooms.room."""
    n = max(1, round((s1-s0)/every))
    for i in range(n):
        p, q = s0+(s1-s0)*i/n, s0+(s1-s0)*(i+1)/n
        w = min(rooms._hw(hull, s, z, inset) for s in (p, q) for z in (z0+.05, z1))
        for sg in (1, -1):
            ship.solid((sg*(w+.15), (p+q)/2-hull.o, (z0+z1)/2), (.3, q-p, z1-z0))


def on_hull(hull, s, q, out=0.0):
    """Transform to a place on the skin: z out, x towards the nose, y round the hull."""
    p = np.array(hull.point(s, q, out))
    x = np.subtract(hull.point(min(s+.1, hull.s1-.01), q), hull.point(s-.1, q))
    x /= np.linalg.norm(x)
    y = np.subtract(hull.point(s, min(q+.004, 1)), hull.point(s, max(q-.004, 0)))
    z = np.cross(x, y)
    z /= np.linalg.norm(z)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, p
    return m


def jets(ship, hull, name, s, q, n=2, r=.05):
    """A row of small thruster mouths flush in the skin, and its mirror image."""
    for sg, side in ((1, "right"), (-1, "left")):
        m = on_hull(hull, s, q if sg > 0 else 1-q)
        for k in range(n):
            c = m @ T((k-(n-1)/2)*r*3.2, 0, 0)
            if detail() < 2:
                ship.outside.join(P.lathe([(r*1.35, -.01), (r*1.35, .008), (r, .012)], TITAN, 16), c)
                ship.outside.join(P.lathe([(r*.4, .001), (r, .012)], "throat", 16).flipped(), c)
                ship.outside.join(P.lathe([(0, .0011), (r*.4, .001)], "throat", 16).flipped(), c)
        ship.engine(f"engine_{name}_{side}", m[:3, 3], m[:3, 2], r, "small")


def heat_panel(ship, name, blade, sign, flip, u0, u1, c0, c1, uv, turn=38):
    """Red panel lying in the wing top. In space it lifts at the back to shed heat; foil below."""
    n = (5, 3, 2)[detail()]
    us, cs = np.linspace(u0, u1, n), np.linspace(c0, c1, n)
    def sheet(lift, mat, up=True):
        v = [blade.at(u, c, 1, lift) for u in us for c in cs]
        t = [uv(1, *blade.local(u, c)) for u in us for c in cs] if mat == "paint" else None
        f = [(i*n+j+1, (i+1)*n+j+1, (i+1)*n+j, i*n+j) for i in range(n-1) for j in range(n-1)]
        return Mesh().add(v, f if up else [q[::-1] for q in f], mat, t, smooth=True)
    if detail() < 2:
        ship.outside.join(flip(sheet(.003, "foil")))
    a, b = (np.array(blade.at(u, c0, 1, .012))*(sign, 1, 1) for u in ((u0, u1) if sign > 0 else (u1, u0)))
    part = ship.part(name, tuple(a))
    part.join(flip(sheet(.014, "paint").join(sheet(.008, "heatred", False))).at(*-a))
    ship.moves(part, "panels", turn=-turn, axis=tuple(b-a))


def paint_heat(reg, blade, map_, u0, u1, c0, c1, ribs=14):
    """The red ribbed face of a heat panel."""
    at = lambda u, c: map_(*blade.local(u, c))
    reg.poly([at(u0, c0), at(u1, c0), at(u1, c1), at(u0, c1)], RED, rough=.5, metal=.1, heat=.8)
    for k in range(ribs):
        c = c0+(c1-c0)*(k+.5)/ribs
        reg.line([at(u0, c), at(u1, c)], 2.2, "#3E0A0A", height=-3, alpha=.8)
    reg.line([at(u0, c0), at(u1, c0), at(u1, c1), at(u0, c1), at(u0, c0)], 2.4, "#0F0E0E", height=-5)


def strake(hull, edge, s0, s1, z, t=.12, bury=.05, step=.4):
    """Sharp shelf along the starboard side between s0 and s1. edge: (s, x) points of its outer line.
    Made in lengths, so the bit across a door can move with the door."""
    es, ex = zip(*sorted(edge))
    s = [v for v in np.linspace(s0, s1, max(2, round((s1-s0)/(step*(1, 2, 4)[detail()]))+1))]
    v = []
    for k in s:
        a, b = hull.half_width(k, z)-bury, float(np.interp(k, es, ex))
        b = max(b, a+bury*.5)
        w = min(1, (b-a-bury)/.12+.15)
        v += [(a, k-hull.o, z+t*w/2), (b, k-hull.o, z+.006), (b, k-hull.o, z-.006), (a, k-hull.o, z-t*w/2)]
    f = [(i*4+j, i*4+j+1, i*4+j+5, i*4+j+4) for i in range(len(s)-1) for j in range(3)]
    n = (len(s)-1)*4
    m = Mesh().add(v, f+[(3, 2, 1, 0), (n, n+1, n+2, n+3)], "composite")
    if detail() < 2:
        m.join(P.tube([v[i*4+1] for i in range(len(s))], .011, pal("#B9B7B2", .35, .8), 6))
    return m


def coves(ship, hull, s0, s1, z0, z1, inset=.14, mat=TITAN, step=.6):
    """Closes the slot where the curved walls meet the ceiling and floor of a rooms.room."""
    ss, mid = hull.lines(step, (), s0, s1), (s0+s1)/2
    for port in (False, True):
        sg = -1 if port else 1
        for z, up in ((z1, 1), (z0, -1)):
            q = hull.q_at(mid, z, port)
            v = []
            for s in ss:
                p = hull.point(s, q, -inset)
                v += [(p[0]-sg*.015, p[1], p[2]-up*.02), (sg*max(.05, hull.half_width(s, z, inset-.03)), s-hull.o, z)]
            f = [(i*2, i*2+1, i*2+3, i*2+2) for i in range(len(ss)-1)]
            n = np.cross(np.subtract(v[1], v[0]), np.subtract(v[3], v[0]))
            if np.dot(n, (0-v[0][0], 0, (z0+z1)/2-v[0][2])) < 0:         # face the middle of the room
                f = [k[::-1] for k in f]
            ship.inside.join(Mesh().add(v, f, mat))


def nose_wall(ship, hull, s, z0, inset=.04):
    """Closes the nose off from the cockpit at the front edge of the glass."""
    top = hull.params(s)[2]
    m = rooms.wall(hull, s, z0, top-.012, inset, "composite", forward=False, rows=16)
    if fine():
        for x in np.linspace(-.55, .55, 7):
            w = x*2*hull.half_width(s, z0+(top-z0)*.35)
            m.join(P.cyl(.014, .012, STEEL, 6).turned("x", 90).at(w*.8, s-hull.o, z0+(top-z0)*.35))
    ship.inside.join(m)


def belly_camera(ship, at):
    """Small domed camera under the belly for hand landings. The mark is where the view starts: it looks
    straight down with the nose at the top of the picture."""
    if fine():
        ship.outside.join(P.cyl(.09, .03, TITAN, 20).at(at[0], at[1], at[2]-.01))
        ship.outside.join(P.lathe([(0, -.05), (.03, -.045), (.055, -.02), (.06, 0)], "glass", 16).at(*at))
    ship.mark("cam_belly", (at[0], at[1], at[2]-.06))
