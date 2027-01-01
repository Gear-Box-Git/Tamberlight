"""Things a person sees from arm's length inside Harrow ships: valves, dials, doors' wheels, beds, lockers, tools, cups.
Wall things are drawn on z = 0 facing +Z with Y up. Standing things stand on z = 0 with their back at y = 0, facing -Y."""
import math
import numpy as np
from shipkit import T, chain, detail, fine, fittings as F, parts, prims, rot, set_round
from shipkit import mats
from shipkit.mats import BLACK, BRASS, COPPER, DARK, RED, STEEL, pal
from shipkit.mesh import Mesh

YEL, GRY, BLK = "#C08F2E", "#8F8E88", "#1C1A18"
YELLOW, PLATE, SOOT = pal(YEL, .55), pal(GRY, .55, .2), pal(BLK, .82)
DULL, LAG, PIPERED = pal("#8A6A28", .65), pal("#B9B3A4", .9), pal("#7E2A20", .5)
PIPEBLUE, OLIVE, CREAM = pal("#35506A", .5), pal("#5D6146", .7), pal("#CFC6AE", .7)
CAST, SLOT, RUST = pal("#77756F", .5, .35), pal("#12110F", .9), pal("#7A3B2A", .95)
HOSE, WHITE, INK = pal("#1A1918", .7), pal("#D9D4C6", .5), pal("#1B1917", .7)
WARM = "#FFC98A"
# Harrow's surfaces: colour, roughness, metal, tile size in metres, pattern
mats.TILE.setdefault("harrow_wall", ("#5B4032", .70, .2, 1.6, "plates"))
mats.TILE.setdefault("harrow_grey", ("#77756F", .62, .3, 1.6, "plates"))
mats.TILE.setdefault("harrow_yellow", (YEL, .58, .1, 2.0, "plates"))
WALL, GREYWALL, YPLATE = "harrow_wall", "harrow_grey", "harrow_yellow"


# ------------------------------------------------------------------ shapes
LIGHT = [False]


def set_light(on=False):
    """For a ship with twenty rooms: small edges stay square, thin bars get six sides, and small fittings are left out,
    so that everything here takes about half the triangles. Call it at the top of build()."""
    LIGHT[0] = on


class Shapes:
    """shipkit's prims, minding set_light()."""

    def __getattr__(self, name):
        return getattr(prims, name)

    def box(self, w, d, h, mat, bevel=0.0, at=(0, 0, 0)):
        return prims.box(w, d, h, mat, 0 if LIGHT[0] and bevel <= .015 else bevel, at)

    def rod(self, a, b, r, mat, n=8):
        return prims.rod(a, b, r, mat, min(n, 6) if LIGHT[0] and r < .016 else n)

    def tube(self, points, r, mat, n=8, corner=0.0):
        thin = LIGHT[0] and r < .016
        return prims.tube(points, r, mat, min(n, 5) if thin else n, 0 if thin else corner)

    def rounded(self, w, h, r, k=None):
        k = k or (1 if LIGHT[0] else None)
        return prims.rounded(w, h, r, k) if k else prims.rounded(w, h, r)

    def cyl(self, r, h, mat, n=16, r2=None, bevel=0.0):
        return prims.cyl(r, h, mat, min(n, 6) if LIGHT[0] and r < .016 else n, r2, 0 if LIGHT[0] and r < .06 else bevel)

    def lathe(self, profile, mat, n=24, *a, **k):
        return prims.lathe(profile, mat, min(n, 7) if LIGHT[0] and max(q for q, _ in profile) < .03 else n, *a, **k)


def pad(sx, sy, sz, mat, r=.04, crown=0.0, sag=0.0, k=2, mid=3):
    """F.pad(), with one step round its edges on the ships that set_light()."""
    return F.pad(sx, sy, sz, mat, r, crown, sag, *((1, min(mid, 1)) if LIGHT[0] and not (crown or sag) else (k, mid)))


P = Shapes()


def front(m):
    """Take something drawn on z = 0 facing +Z and stand it up facing -Y."""
    return m.turned("x", 90)


def scaled(m, k):
    return m.moved(np.diag([k, k, k, 1.0]))


def plate(outline, z0, z1, mat):
    """Flat piece of any outline, counter-clockwise."""
    m = P.sheet(outline, [], z1, mat).join(P.sheet(outline, [], z0, mat).flipped())
    n = len(outline)
    v = [(x, y, z) for z in (z0, z1) for x, y in outline]
    return m.join(Mesh().add(v, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], mat))


def torus(r, thick, mat, n=8, k=8):
    return P.lathe([(r+thick*math.cos(t), thick*math.sin(t)) for t in np.linspace(0, 2*math.pi, k+1)], mat, n)


def cable(points, r=.01, mat=HOSE, n=8, steps=4):
    """Slack cable or hose, curving smoothly through the points."""
    p = [np.asarray(q, float) for q in points]
    p = [2*p[0]-p[1]]+p+[2*p[-1]-p[-2]]
    k = steps if fine() else 2
    out = [p[1]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, k+1)[1:]:
            out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return P.tube(out, r, mat, min(n, 7) if r < .02 else n)


def coil(r, pitch, turns, thick, mat, k=22, n=7):
    """Winding round +Z, starting at z = 0."""
    a = np.linspace(0, 2*math.pi*turns, int(k*turns)+1)
    return P.tube([(r*math.cos(t), r*math.sin(t), pitch*t/2/math.pi) for t in a], thick, mat, n)


def windings(r, w, n, mat):
    """n turns of wire side by side on a drum w long, from z = 0 along +Z. Cheaper than coil()."""
    d = w/n
    p = [(r+d*.35*(1-2*k if fine() else 0), d*(i+k/2+.25)) for i in range(n if fine() else 1) for k in range(2)]
    return P.lathe([(r-.004, 0)]+p+[(r, w), (r-.004, w)], mat, 8)


def quads(rects, z, mat):
    """Flat marks lying on a face at height z. rects: (x0, y0, x1, y1)."""
    m = Mesh()
    for x0, y0, x1, y1 in rects:
        m.add([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], mat)
    return m


def stripes(w, h, pitch=.16, mat=INK, z=0.0):
    """Slanted warning bars filling a w x h strip, as real shapes with sharp edges."""
    m, lean = Mesh(), h
    x = -w/2-lean
    while x < w/2:
        p = [(x, -h/2), (x+pitch/2, -h/2), (x+pitch/2+lean, h/2), (x+lean, h/2)]
        for edge, keep in ((-w/2, 1), (w/2, -1)):               # cut at both ends
            q = []
            for (ax, ay), (bx, by) in zip(p, p[1:]+p[:1]):
                da, db = (ax-edge)*keep, (bx-edge)*keep
                if da >= 0:
                    q.append((ax, ay))
                if da*db < 0:
                    t = da/(da-db)
                    q.append((ax+(bx-ax)*t, ay+(by-ay)*t))
            p = q
            if len(p) < 3:
                break
        if len(p) > 2 and np.ptp([a for a, _ in p]) > .004:
            m.add([(a, b, z) for a, b in p], [tuple(range(len(p)))], mat)
        x += pitch
    return m


def cloth(grid, mat, thick=.012, back=False):
    """Skin over a grid of points [i][j], facing the side where i then j turn counter-clockwise, with a folded edge all round."""
    g = np.asarray(grid, float)
    a, b = g.shape[:2]
    n = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    low = g-n*thick
    at = lambda i, j: i*b+j
    f = [(at(i, j), at(i+1, j), at(i+1, j+1), at(i, j+1)) for i in range(a-1) for j in range(b-1)]
    m = Mesh().add(g.reshape(-1, 3), f, mat, smooth=True)
    if back:
        m.join(Mesh().add(low.reshape(-1, 3), [q[::-1] for q in f], mat, smooth=True))
    rim = [(i, 0) for i in range(a)]+[(a-1, j) for j in range(1, b)]+[(i, b-1) for i in range(a-2, -1, -1)]+[(0, j) for j in range(b-2, 0, -1)]
    k = len(rim)
    v = [g[p] for p in rim]+[low[p] for p in rim]
    return m.join(Mesh().add(v, [(k+i, k+(i+1) % k, (i+1) % k, i) for i in range(k)], mat, smooth=True))


def bolts(points, r=.012, h=.008, mat=STEEL):
    """Hex heads standing on (x, y, z)."""
    k = 4 if r < (.013 if LIGHT[0] else .0085) else 6
    m, c = Mesh(), [(math.cos(a), math.sin(a)) for a in np.arange(k)*2*math.pi/k+.3]
    if fine():
        for x, y, z in points:
            v = [(x+r*a, y+r*b, z) for a, b in c]+[(x+r*.94*a, y+r*.94*b, z+h) for a, b in c]
            m.add(v, [(i, (i+1) % k, k+(i+1) % k, k+i) for i in range(k)]+[tuple(range(k, 2*k))], mat)
    return m


def grip(ln=.13, r=.006, stand=.032, mat=STEEL):
    """Bar handle along X on z = 0 facing +Z. Cheaper than F.handle(), for rows of cupboards."""
    return P.tube([(-ln/2, 0, 0), (-ln/2, 0, stand), (ln/2, 0, stand), (ln/2, 0, 0)], r, mat, 7)


# ------------------------------------------------------------------ pipes
def handwheel(r=.18, mat=RED, spokes=3, high=.07):
    """Valve wheel standing on z = 0, axis +Z."""
    m = torus(r, r*.09, mat, 12 if LIGHT[0] else 18, 4 if LIGHT[0] else 5).at(0, 0, high)
    for i in range(spokes):
        t = 2*math.pi*i/spokes
        m.join(P.rod((0, 0, high*.8), (r*math.cos(t), r*math.sin(t), high), r*.055, mat, 3 if LIGHT[0] else 6))
    if LIGHT[0]:
        return m.join(P.lathe([(r*.24, high*.5), (r*.22, high*.98), (0, high)], mat, 6)).join(P.rod((0, 0, 0), (0, 0, high*.6), r*.10, STEEL, 5))
    m.join(P.lathe([(r*.10, 0), (r*.10, high*.6), (r*.24, high*.6), (r*.22, high*.98), (0, high*.98)], [STEEL, mat, mat, mat], 8))
    return m.join(bolts([(0, 0, high*.98)], r*.11, .010))


def valve(r, wheel=.13, mat=RED, body=CAST):
    """Gate valve on a pipe of radius r that runs along X through the origin. The wheel stands out along +Z."""
    if LIGHT[0]:
        m = P.lathe([(r, -2.2*r), (r*1.75, -2.15*r), (r*1.75, -1.75*r), (r*1.3, -1.6*r), (r*1.3, 1.6*r), (r*1.75, 1.75*r), (r*1.75, 2.15*r), (r, 2.2*r)], body, 8).turned("y", 90)
        m.join(P.lathe([(r, r), (r, r*1.6), (r*1.3, r*1.6), (r*1.3, r*1.85), (max(.008, r*.2), r*1.85), (max(.008, r*.2), r*2.6)], body, 8))
        return m.join(handwheel(wheel, mat, high=.05).at(0, 0, r*2+.005))
    m = P.rod((-1.9*r, 0, 0), (1.9*r, 0, 0), r*1.32, body, 12)
    for s in (-1, 1):
        m.join(P.rod((s*1.75*r, 0, 0), (s*2.15*r, 0, 0), r*1.75, body, 12))
        if fine() and not LIGHT[0]:
            m.join(bolts(parts.round_about(r*1.5, 5 if r > .05 else 3), r*.17, r*.14).turned("y", 90*s).at(s*2.15*r, 0, 0))
    m.join(P.cyl(r*1.0, r*1.9, body, 8)).join(P.cyl(r*1.35, r*.3, body, 8, bevel=.002).at(0, 0, r*1.55))
    m.join(P.cyl(max(.008, r*.2), r+.045, STEEL, 10).at(0, 0, r*1.5))
    return m.join(handwheel(wheel, mat, high=.05).at(0, 0, r*2+.005))


def ring_end(r, free=False):
    """Bolted ring where a pipe meets a wall, on z = 0. Like F.collar, with half the triangles.
    free: a closed flange for the end of a pipe that meets no wall."""
    w = max(.018, min(.05, r*.7))
    if LIGHT[0]:
        m = P.lathe(([(0, 0)] if free else [])+[(r+w, 0), (r+w*.92, .012+.4*w*free), (r, .030+.4*w*free)], PLATE, 8)
        return m.join(bolts([((r+w*.66)*math.cos(a), (r+w*.66)*math.sin(a), .012+.4*w*free) for a in np.arange(4)*math.pi/2+.3], w*.17, .008, DARK)) if r > .07 else m
    m = P.lathe(([(0, 0)] if free else [])+[(r+w, 0), (r+w, .010+.4*w*free), (r+w*.45, .012+.4*w*free), (r, .034)], PLATE, 10 if LIGHT[0] else 12)
    m.join(bolts([((r+w*.72)*math.cos(a), (r+w*.72)*math.sin(a), .010) for a in np.arange(3 if LIGHT[0] else 4)*2*math.pi/(3 if LIGHT[0] else 4)+.3], w*.17, .006, DARK))
    return m


def pipe(points, r, mat, clamps=2.6, flange=True, corner=None, to=None):
    """Pipe with a bolted collar where each end meets a wall or a machine.
    flange: True both ends, 0 or 1 only that end, False none. to: from the pipe's middle to the wall or ceiling that holds it."""
    clamps *= 2.3 if LIGHT[0] else 1
    m = P.tube(points, r, mat, 10 if LIGHT[0] else 12, corner if corner is not None else r*2.5)
    if not fine():
        return m
    ends = {True: (0, 1), False: ()}.get(flange, (flange,)) if isinstance(flange, bool) else (flange,)
    for e in ends:
        a, b = (points[0], points[1]) if e == 0 else (points[-1], points[-2])
        m.join(ring_end(r), P.between(a, b))
    for a, b in zip(points, points[1:]):
        ln = float(np.linalg.norm(np.subtract(b, a)))
        f = P.between(a, b)
        n = max(1 if to is not None and ln > .5 else 0, int(ln/clamps))
        for i in range(n):
            g = f @ T(0, 0, ln*(i+.5)/n)
            m.join(P.lathe([(r, -.015), (r+.008, 0), (r, .015)], "darkmetal", 10 if LIGHT[0] else 12), g)
            if to is None:
                continue
            d = np.linalg.inv(f)[:3, :3] @ np.asarray(to, float)
            if abs(d[2]) > .5*np.linalg.norm(d):
                continue
            far = float(np.linalg.norm(d))
            h = g @ rot("z", math.degrees(math.atan2(d[1], d[0])))
            m.join(P.box(max(.006, far-r), .022, .024, "darkmetal", 0, ((far+r)/2, 0, 0)), h)
            m.join(P.box(.008, min(.16, r*1.6+.05), .05, "darkmetal", 0, (far-.004, 0, 0)), h)
    return m


def pipes(ship, x, z, y0, y1, side, spec=None, valves=True, through=(), frame=.08, turn_in=()):
    """A bank of pipes along a wall at x (side = which way the wall faces: 1 if the room is towards +x), from end wall to end wall.
    spec: (height above z, radius, material). through: y of the frames the pipes run through, each `frame` thick.
    turn_in: 0 and/or 1, the ends that stop short of an end wall and turn into this one instead."""
    spec = spec or [(.0, .05, LAG), (.17, .06, YELLOW), (.36, .08, PIPEBLUE), (1.15, .035, STEEL), (1.3, .06, PIPERED), (1.46, .03, STEEL)]
    for dz, r, mat in spec:
        o = r+.05
        a, b = (y0+r if 0 in turn_in else y0), (y1-r if 1 in turn_in else y1)
        p = [(x, a, z+dz)]*(0 in turn_in)+[(x+side*o, a, z+dz), (x+side*o, b, z+dz)]+[(x, b, z+dz)]*(1 in turn_in)
        ship.inside.join(pipe(p, r, mat, to=(-side*o, 0, 0), corner=min(r*2, o*.8)))
        for y in through if fine() and not LIGHT[0] else ():
            for s in (-1, 1):
                ship.inside.join(P.lathe([(r+.022, 0), (r, .014)], "rubber", 12).turned("x", -90*s).at(x+side*o, y+s*frame/2, z+dz))
    if fine() and valves:
        n = max(1, int((y1-y0)/6))
        for i in range(n):
            dz, r, _ = spec[(i*2+1) % len(spec)]
            y = y0+(y1-y0)*(i+.62)/n
            ship.inside.join(valve(r, max(.07, min(.13, r*2)), RED if i % 2 else YELLOW).turned("z", 90).turned("y", 90*side).at(x+side*(r+.05), y, z+dz))


# ------------------------------------------------------------------ dials and switches
def screws(w, h, z, r=.006):
    m = bolts([(x, y, z) for x in (-w/2, w/2) for y in (-h/2, h/2)], r, .003, DARK)
    return m


def gauges(n=3, r=.09, needles=(30, 200, 110)):
    """Plate of round dials on z = 0 facing +Z, in a row along X."""
    w, h = n*r*2.5+.04, r*2.9
    m = P.box(w, h, .02, CAST, .005, (0, 0, .01)).join(screws(w-.03, h-.03, .02))
    for i in range(n):
        x = (i-(n-1)/2)*r*2.5
        if LIGHT[0]:
            m.join(P.lathe([(r, .02), (r*.98, .054), (r*.84, .042)], BRASS, 8).at(x)).join(P.lathe([(r*.86, .0425), (0, .0425)], CREAM, 8).at(x))
        else:
            m.join(P.lathe([(r, .02), (r, .050), (r*.94, .057), (r*.86, .057), (r*.84, .042)], BRASS, 8).at(x)).join(P.cyl(r*.85, .022, CREAM, 8).at(x, 0, .020))
        t = math.radians(needles[i % len(needles)])
        c, s = math.cos(t), math.sin(t)
        if fine():
            for k in range(11):                                 # scale, with a red end
                a = math.radians(225-27*k)
                u = np.array([math.cos(a), math.sin(a)])
                q = np.array([-u[1], u[0]])*r*(.028 if k % 5 else .045)
                p = [u*r*.80+q, u*r*(.68 if k % 5 else .60)+q, u*r*(.68 if k % 5 else .60)-q, u*r*.80-q]
                m.add([(x+a_, b_, .0455) for a_, b_ in p], [(0, 1, 2, 3)], RED if k > 8 else INK)
            m.add([(x+c*r*.72, s*r*.72, .050), (x-s*r*.05-c*r*.16, c*r*.05-s*r*.16, .050), (x+s*r*.05-c*r*.16, -c*r*.05-s*r*.16, .050)], [(0, 1, 2)], INK)
            m.join(P.cyl(r*.09, .012, BRASS, 5 if LIGHT[0] else 8).at(x, 0, .042))
    return m


def switches(cols, rows, pitch=.07, seed=1):
    """Panel of toggles, push buttons and small lamps on z = 0 facing +Z, ruled off in groups."""
    rng = np.random.default_rng(seed)
    w, h = cols*pitch+.06, rows*pitch+.06
    m = P.box(w, h, .025, DARK, .006, (0, 0, .0125)).join(screws(w-.025, h-.025, .025, .005))
    if fine():
        lines = [(-w/2+.03, (j-rows/2)*pitch-.001, w/2-.03, (j-rows/2)*pitch+.001) for j in range(2, rows, 2)]
        lines += [((i-cols/2)*pitch-.001, -h/2+.03, (i-cols/2)*pitch+.001, h/2-.03) for i in range(4, cols, 4)]
        m.join(quads(lines, .0285, CREAM))
    for i in range(cols):
        for j in range(rows):
            x, y, k = (i-(cols-1)/2)*pitch, (j-(rows-1)/2)*pitch, rng.random()
            if LIGHT[0] and fine():
                if k < .24:
                    m.join(P.lathe([(.010, .025), (.007, .034), (0, .034)], ("lightamber", "lightgreen", "lightred")[int(rng.integers(3))], 6).at(x, y))
                elif k < .40:
                    m.join(P.lathe([(.017, .025), (.015, .042), (0, .042)], (RED, CREAM, YELLOW)[int(rng.integers(3))], 7, smooth=False).at(x, y))
                else:
                    e = 1 if k > .7 else -1
                    v = [(x+a*.0065, y+b*.0065, .025) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]+[(x+a*.004, y+e*.011+b*.004, .052) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    m.add(v, [(q, (q+1) % 4, 4+(q+1) % 4, 4+q) for q in range(4)]+[(4, 5, 6, 7)], WHITE)
            elif k < .24:
                m.join(P.lathe([(.011, .025), (.011, .030), (.008, .031)], STEEL, 8, smooth=False).at(x, y))
                m.join(P.cyl(.0085, .009, ("lightamber", "lightgreen", "lightred")[int(rng.integers(3))], 7, r2=.006).at(x, y, .025))
            elif k < .40:
                m.join(P.cyl(.020, .005, STEEL, 8).at(x, y, .025)).join(P.cyl(.015, .012, (RED, CREAM, YELLOW)[int(rng.integers(3))], 12, r2=.014).at(x, y, .030))
            else:
                e = .010 if k > .7 else -.010
                m.join(P.cyl(.0075, .027, WHITE, 5, r2=.0045).turned("x", -e*2200).at(x, y, .024))
    return m


def bulb(ship, name, pos, energy=1.0, reach=6.0):
    """Caged warm bulb hanging from a ceiling at pos, with its light."""
    glass = [(0, -.175), (.022, -.170), (.036, -.150), (.042, -.115), (.036, -.075), (.028, -.052)]
    if LIGHT[0]:
        m = P.lathe([(.066, -.060), (.066, -.020), (.085, 0)], "darkmetal", 8).join(P.lathe(glass[1::2]+[(.03, -.055)], "lightwarm", 8)).join(P.lathe([(0, -.060), (.066, -.060)], "darkmetal", 8).flipped())
        m.join(P.lathe([(0, -.171), (.022, -.170)], "lightwarm", 6).flipped())
        for t in (.4, .4+math.pi/2) if fine() else ():           # two hoops for a cage
            c, s = math.cos(t), math.sin(t)
            m.join(P.tube([(.058*c, .058*s, -.05), (.05*c, .05*s, -.18), (-.05*c, -.05*s, -.18), (-.058*c, -.058*s, -.05)], .0045, "darkmetal", 3))
        ship.inside.join(m.at(*pos))
        ship.lamp(name, (pos[0], pos[1], pos[2]-.24), WARM, energy, reach)
        return
    m = P.cyl(.085, .012, "darkmetal", 8).at(z=-.012).join(P.cyl(.060, .045, "darkmetal", 8, bevel=.006).at(z=-.055))
    m.join(P.lathe(glass, "lightwarm", 8))
    if fine():
        for k in range(4):
            c, s = math.cos(math.pi*k*.5+.4), math.sin(math.pi*k*.5+.4)
            m.join(P.tube([(.056*c, .056*s, -.045), (.063*c, .063*s, -.12), (.048*c, .048*s, -.178), (0, 0, -.198)], .0042, "darkmetal", 5))
        m.join(torus(.063, .0042, "darkmetal", 8, 5).at(0, 0, -.115))
        m.join(bolts([(.073*math.cos(a), .073*math.sin(a), 0) for a in (0, 2.1, 4.2)], .006, .005).turned("x", 180).at(0, 0, -.012))
    ship.inside.join(m.at(*pos))
    ship.lamp(name, (pos[0], pos[1], pos[2]-.24), WARM, energy, reach)


# ------------------------------------------------------------------ things on walls
def hose_coil(r=.26, mat=HOSE, turns=3):
    """Hose hung over a saddle, on a wall at z = 0 facing +Z, its brass nozzle clipped beside it."""
    turns -= LIGHT[0] and turns > 2
    n, top = 16 if LIGHT[0] else 20, r*1.2
    p = []
    for i in range(n*turns+1):
        t, a = i/n, 2*math.pi*i/n
        w = r*(1+.05*math.sin(t*2.1))
        h = r*(1.2+.07*math.sin(t*1.7))
        p.append((w*math.sin(a), top-h+h*math.cos(a), .055+.037*t))
    m = P.tube(p, .018, mat, 5 if LIGHT[0] else 7)
    d = .06+.037*turns
    m.join(P.lathe([(.060, 0), (.060, d), (.046, d), (.046, 0)], CAST, 8, arc=180).at(0, top-.080, 0))
    m.join(P.box(.20, .16, .010, CAST, .003, (0, top-.055, .005))).join(P.box(.12, .012, .05, CAST, .003, (0, top-.005, d)))
    if fine():
        x = p[-1][0]
        m.join(cable([p[-1], (x+r*.62, top-.045, d-.02), (r*1.28, top-.16, .05), (r*1.28, top-.24, .035)], .018, mat, 9))
        m.join(P.lathe([(.024, 0), (.024, .05), (.017, .06), (.013, .15), (.018, .16), (.018, .18), (.010, .18)], BRASS, 8).turned("x", 90).at(r*1.28, top-.23, .035))
        m.join(P.box(.075, .022, .03, CAST, .003, (r*1.28, top-.30, .014))).join(screws(.16, .12, .010).at(0, top-.055, 0))
    return m


def fire_bottle():
    """Red bottle standing on z = 0 with its plate, lever, dial and hose, like P.extinguisher() with a fifth of the triangles."""
    r, brass = .0695, pal("#A98B4C", .35, .9)
    m = P.lathe([(.052, 0), (.066, .008), (r, .026), (r, .398), (.062, .432), (.042, .455), (.021, .464), (.021, .480)], RED, 16)
    if not fine():
        return m.join(P.box(.03, .10, .04, BLACK, 0, (0, -.02, .50)))
    def plate(z0, z1, a, mat, lift, mid=0):
        return P.lathe([(r+lift, z0), (r+lift, z1)], mat, max(2, round(a/18)), arc=a).turned("z", -90+mid-a/2)
    m.join(plate(.10, .235, 108, WHITE, .0012)).join(plate(.205, .235, 108, YELLOW, .0042)).join(P.lathe([(r+.001, .036), (r+.001, .048)], BLACK, 16))
    for k in range(3):
        m.join(plate(.118+.026*k, .130+.026*k, 72, DARK, .0042))
    m.join(P.box(.030, .028, .042, brass, 0, (0, 0, .498))).join(P.cyl(.0145, .012, CREAM, 8).turned("x", 90).at(0, -.012, .497))
    m.join(P.box(.115, .022, .005, BLACK).turned("y", -6).at(-.055, 0, .514)).join(P.box(.125, .020, .005, BLACK).turned("y", 12).at(-.050, 0, .542)).join(P.box(.02, .018, .03, BLACK, 0, (.004, 0, .526)))
    m.join(P.tube([(.012, 0, .494), (.070, -.002, .492), (.094, -.010, .430), (.0905, -.010, .200)], .0085, BLACK, 6, .035))
    return m.join(P.lathe([(.010, .218), (.013, .205), (.018, .100), (0, .108)][::-1], BLACK, 8).at(.0905, -.010, 0)).join(P.box(.022, .024, .012, DARK, 0, (.079, -.006, .19)))


def extinguisher():
    """Fire bottle in its bracket. The bracket's plate is on y = 0; stands out along -Y, foot of the bracket on z = 0."""
    m = fire_bottle().at(0, -.115, .012)
    m.join(P.box(.12, .012, .46, CAST, .003, (0, -.006, .26))).join(P.box(.17, .19, .010, CAST, .003, (0, -.10, .006)))
    for z in (.13, .33):
        m.join(P.lathe([(.077, -.014), (.083, 0), (.077, .014)], STEEL, 8).at(0, -.115, z))
        m.join(P.box(.05, .036, .024, STEEL, .003, (0, -.026, z))).join(P.box(.030, .012, .034, DARK, .003, (0, -.201, z)))
    return m


def louvre(w, h, mat=CAST, pitch=.045):
    """Vent with slanted slats in a screwed frame, on z = 0 facing +Z."""
    a = [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]
    b = [(x-math.copysign(.024, x), y-math.copysign(.024, y)) for x, y in a]
    m = P.ring(a, b, 0, .018, mat).join(quads([(b[0][0], b[0][1], b[2][0], b[2][1])], .003, SLOT))
    n = max(2, int((h-.05)/pitch))
    for k in range(n):
        m.join(P.box(w-.046, .034, .003, mat).turned("x", 38).at(0, -h/2+.024+(h-.048)*(k+.5)/n, .012))
    return m.join(screws(w-.024, h-.024, .018, .005))


def junction(w=.3, h=.34, mat=CAST):
    """Cable box with a hinged lid, a latch and glands underneath, on z = 0 facing +Z."""
    m = P.box(w, h, .11, mat, .010, (0, 0, .055)).join(P.box(w+.012, h+.012, .018, mat, .006, (0, 0, .121)))
    for y in (-h*.3, h*.3):
        m.join(P.rod((-w/2-.010, y-.03, .121), (-w/2-.010, y+.03, .121), .009, STEEL, 10))
    m.join(P.box(.022, .06, .012, STEEL, .003, (w/2-.03, 0, .136)))
    for x in np.linspace(-w*.28, w*.28, 3):
        m.join(P.cyl(.019, .03, STEEL, 6).turned("x", 90).at(x, -h/2+.002, .055))
    t = min(w, h)*.24                                            # shock warning
    m.add([(-t, h*.02, .1335), (t, h*.02, .1335), (0, h*.02+t*1.7, .1335)], [(0, 1, 2)], YELLOW)
    z = [(.12, 1.25), (-.22, .72), (.02, .72), (-.12, .22), (.24, .85), (.0, .85)]
    return m.join(P.sheet([(x*t, h*.02+y*t) for x, y in z], [], .137, INK))


def intercom():
    """Wall telephone: handset on its cradle, curly cord, speaker and call lamp. On z = 0 facing +Z, 0.2 x 0.32 m."""
    m = P.box(.20, .32, .045, OLIVE, .012, (0, 0, .0225))
    for y in (.085, -.085):
        m.join(P.box(.055, .05, .035, DARK, .008, (-.045, y, .055)))
        m.join(P.box(.060, .062, .036, BLACK, .014, (-.045, y, .088)))
    m.join(P.tube([(-.045, .085, .098), (-.045, .062, .112), (-.045, -.062, .112), (-.045, -.085, .098)], .013, BLACK, 8))
    m.join(quads([(.015, -.012+.018*k, .080, -.004+.018*k) for k in range(5)], .0485, SLOT))
    m.join(P.cyl(.011, .010, "lightamber", 8).at(.048, .115, .045)).join(P.cyl(.016, .012, RED, 8, bevel=.002).at(.048, -.07, .045))
    if fine():
        q = [(-.045+.02*t, -.112-.16*math.sin(math.pi*t*.96), .075-.04*t) for t in np.linspace(0, 1, 34)][::3 if LIGHT[0] else 1]
        q = [(x+.055*k/(len(q)-1)+.010*math.cos(k*1.57), y+.010*math.sin(k*1.57)*.4, z+.010*math.sin(k*1.57)) for k, (x, y, z) in enumerate(q)]
        m.join(P.tube(q, .0035, BLACK, 4))
    return m.join(screws(.17, .29, .045, .005))


def board(w, h, mat=CAST):
    """Framed steel board for papers, on z = 0 facing +Z, with a clip along the top."""
    a = P.rounded(w, h, .02)
    m = P.ring(a, P.rounded(w-.05, h-.05, .008), 0, .022, YELLOW).join(P.box(w-.04, h-.04, .008, mat, 0, (0, 0, .004)))
    return m.join(P.box(w*.6, .022, .014, STEEL, .004, (0, h/2-.055, .014))).join(screws(w-.026, h-.026, .022, .005))


def tray(w, d, mat=STEEL, lip=.05, bracket=True):
    """Shelf with a lip, its back on y = 0, top face on z = 0, on brackets below."""
    m = P.box(w, d, .010, mat, .002, (0, -d/2, -.005)).join(P.box(w, .010, lip+.01, mat, .003, (0, -d+.005, lip/2-.005)))
    for x in (-w/2+.005, w/2-.005):
        m.join(P.box(.010, d, lip+.01, mat, .003, (x, -d/2, lip/2-.005)))
    if bracket:
        for x in ([-w/2+.12, w/2-.12] if w > .5 else [0]):
            m.join(P.box(.035, .008, d*.75, mat, .002, (x, -.004, -.01-d*.375))).join(P.box(.035, d*.85, .008, mat, .002, (x, -d*.43, -.014)))
            m.join(P.rod((x, -.006, -d*.68), (x, -d*.8, -.015), .008, mat, 8))
    return m


# ------------------------------------------------------------------ lockers, tools
def locker(w=.6, d=.45, h=1.9, mat=OLIVE, shift=0.0):
    """Steel locker on z = 0, back on y = shift, facing -Y."""
    y = shift
    m = P.box(w, d-.022, h-.08, mat, .008, (0, y-(d-.022)/2, h/2+.04)).join(P.box(w-.05, d-.06, .09, SOOT, 0, (0, y-d/2+.01, .045)))
    m.join(P.box(w-.024, .020, h-.13, mat, .005, (0, y-d+.010, h/2+.04)))
    if not fine():
        return m
    f = y-d
    for z in (h*.80, .30):                                       # louvres
        for k in range(4):
            if not LIGHT[0]:
                m.join(P.box(w*.46, .020, .004, mat).turned("x", 35).at(0, f-.002, z+k*.034))
            m.join(P.box(w*.46, .003, .010, SLOT, 0, (0, f-.0018, z+k*.034-.010)) if not LIGHT[0] else front(quads([(-w*.23, -.007, w*.23, .007)], 0, SLOT)).at(0, f-.003, z+k*.034-.010))
    x = w*.36
    g = P.box(.050, .15, .008, STEEL, .003, (0, 0, .004)).join(P.cyl(.014, .034, STEEL, 8).at(0, .02, .008))
    g.join(P.tube([(0, .02, .036), (-.028, .02, .042), (-.105, .02, .042)], .008, STEEL, 10, .018)).join(P.cyl(.009, .003, SLOT, 8).at(0, -.045, .008))
    m.join(front(g).at(x, f, h*.54))
    for z in (.32, h*.5, h-.25):                                 # hinges
        m.join(P.rod((-w/2+.008, f-.001, z-.04), (-w/2+.008, f-.001, z+.04), .008, STEEL, 10))
    return m


def toolbox(mat=RED):
    """Steel toolbox standing on the origin, 0.5 m along X, with a pitched lid, clasps and a carrying bar."""
    w, d, h = .50, .22, .15
    m = P.box(w, d, h, mat, .006, (0, 0, h/2+.008))
    m.join(P.box(w+.008, d+.008, .014, mat, .004, (0, 0, h+.004)))
    prof = [(-d/2, 0), (d/2, 0), (d/2, .022), (.045, .075), (-.045, .075), (-d/2, .022)]
    lid = P.slab(prof, -w/2, w/2, mat).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, h+.013], [0, 0, 0, 1.0]]))
    m.join(lid)
    if not fine():
        return m
    m.join(P.tube([(-.15, 0, h+.088), (-.15, 0, h+.125), (.15, 0, h+.125), (.15, 0, h+.088)], .007, STEEL, 9, .018))
    m.join(P.rod((-.065, 0, h+.125), (.065, 0, h+.125), .012, BLACK, 8))
    for x in (-.15, .15):
        m.join(P.box(.035, .05, .006, STEEL, .002, (x, 0, h+.090)))
        for s in (-1, 1):
            if s < 0:
                m.join(P.box(.040, .008, .060, STEEL, .003, (x, s*(d/2+.004), h+.002))).join(P.rod((x-.018, s*(d/2+.011), h-.012), (x+.018, s*(d/2+.011), h-.012), .005, STEEL, 8))
            else:
                m.join(P.rod((x-.035, s*(d/2+.005), h+.010), (x+.035, s*(d/2+.005), h+.010), .006, STEEL, 8))
    for x in (-1, 1):                                            # rubber feet and corner guards
        for y in (-1, 1):
            m.join(P.box(.04, .04, .010, BLACK, .002, (x*(w/2-.03), y*(d/2-.03), .005)))
            m.join(P.box(.024, .024, .05, DARK, .004, (x*(w/2-.009), y*(d/2-.009), .036)))
    return m


def spanner(ln=.24, mat=STEEL):
    """Open jaw at the top, ring at the bottom. Flat on z = 0, along Y, centred."""
    r, w = ln*.105, ln*.045
    c = ln/2-r
    jaw = [(r*math.cos(a), c+r*math.sin(a)) for a in np.radians(np.linspace(-55, 52, 9))]
    jaw += [(r*.42, c+r*.98), (r*.42, c+r*.12), (-r*.42, c+r*.12), (-r*.42, c+r*.98)]
    jaw += [(r*math.cos(a), c+r*math.sin(a)) for a in np.radians(np.linspace(128, 235, 9))]
    m = plate(jaw+[(-w, -c+r*.8), (w, -c+r*.8)], 0, ln*.028, mat)
    return m.join(P.lathe([(r*.55, 0), (r*.98, 0), (r*.98, ln*.04), (r*.55, ln*.04), (r*.55, 0)], mat, 8).at(0, -c, 0))


def hammer(ln=.30):
    m = P.lathe([(0, 0), (.013, .003), (.015, .06), (.011, .12), (.011, ln*.8), (0, ln*.8)], pal("#8A6338", .6), 14).turned("x", -90).at(0, -ln*.42, .024)
    m.join(P.box(.030, .034, .034, STEEL, .004, (0, ln*.40, .024))).join(P.rod((.012, ln*.40, .024), (.058, ln*.40, .024), .016, STEEL, 8))
    return m.join(P.slab([(-.060, -.004), (-.012, -.014), (-.012, .014), (-.060, .004)], -.014, .014, STEEL).at(0, ln*.40, .024))


def driver(ln=.24, mat=RED):
    m = P.lathe([(0, 0), (.013, .003), (.015, .02), (.014, .075), (.008, .10)], mat, 10).turned("x", -90).at(0, -ln/2, .016)
    m.join(P.rod((0, -ln/2+.095, .016), (0, ln/2-.012, .016), .0035, STEEL, 8))
    return m.join(P.box(.008, .016, .0018, STEEL, 0, (0, ln/2-.008, .016)))


def pliers(ln=.20, mat=PIPEBLUE):
    m = Mesh()
    for s in (-1, 1):
        m.join(P.tube([(s*.030, -ln*.52, .012), (s*.034, -ln*.25, .012), (s*.026, ln*-.08, .012), (s*.008, ln*.10, .012)], .0075, mat, 6))
        m.join(P.slab([(s*.001, ln*.08), (s*.017, ln*.10), (s*.015, ln*.28), (s*.004, ln*.45), (s*.001, ln*.45)][::s], .004, .020, STEEL))
    return m.join(P.cyl(.014, .024, STEEL, 8).at(0, ln*.12, 0))


def tool_wall(w=3.4, h=.95, seed=2):
    """Steel board of hand tools, each on its own pegs, on z = 0 facing +Z."""
    m = P.box(w, h, .014, CAST, .003, (0, 0, .007))
    for y in (-h/2, h/2):
        m.join(P.box(w+.03, .035, .03, YELLOW, .005, (0, y, .015)))
    for x in (-w/2, w/2):
        m.join(P.box(.035, h, .03, YELLOW, .005, (x, 0, .015)))
    if not fine():
        return m
    gap = .33 if LIGHT[0] else .24
    n = int((w-.2)/gap)
    for i in range(n):
        x = (i-(n-1)/2)*gap
        for row, y in enumerate((h*.23, -h*.22)):
            k = (i*2+row*3+i//5) % 7
            t = [spanner(.16+.02*(i % 7)), spanner(.30-.02*(i % 6)), driver(.24+.02*(i % 3), (RED, YELLOW, PIPEBLUE)[i % 3]), hammer(.31),
                 spanner(.20+.02*(i % 4)), pliers(.21, (PIPEBLUE, RED)[i % 2]), driver(.20, (YELLOW, OLIVE)[i % 2])][k]
            top = {2: -.02, 3: .105, 5: .05, 6: -.005}.get(k, .05)
            m.join(t.at(x, y, .010 if k == 3 else .018))
            for s in ((-.024, .024) if k in (3, 5) else (-.019, .019) if k in (2, 6) else (0,)):   # pegs
                m.join(P.rod((x+s, y+top-(.03 if k in (3, 5) else 0), .012), (x+s, y+top-(.03 if k in (3, 5) else 0), .062), .004, DARK, 8))
    return m


def vice(mat=PIPEBLUE):
    """Bench vice on z = 0, jaws opening towards -Y, 0.16 m wide."""
    m = P.cyl(.085, .022, mat, 8, bevel=.004).join(P.cyl(.062, .05, mat, 8, r2=.052).at(0, 0, .02))
    m.join(P.box(.11, .16, .055, mat, .012, (0, .015, .095)))
    m.join(P.box(.155, .055, .085, mat, .010, (0, .045, .145))).join(P.box(.155, .050, .085, mat, .010, (0, -.095, .145)))
    m.join(P.box(.075, .22, .045, mat, .008, (0, -.075, .095)))
    for y in (.013, -.066):
        m.join(P.box(.16, .010, .045, STEEL, .002, (0, y, .170)))
    m.join(P.rod((0, -.26, .098), (0, -.10, .098), .015, STEEL, 8)).join(P.rod((0, -.275, .098), (0, -.235, .098), .024, STEEL, 8))
    m.join(P.rod((-.095, -.255, .135), (.075, -.255, .060), .0065, STEEL, 10))
    for x, z in ((-.095, .135), (.075, .060)):
        m.join(P.lathe([(0, -.012), (.009, -.009), (.012, 0), (.009, .009), (0, .012)], STEEL, 8).at(x, -.255, z))
    return m.join(bolts([(.068*math.cos(a), .068*math.sin(a), .022) for a in (.8, 2.4, 3.9, 5.5)], .008, .007))


def drill_head(r=.3, w=.34, rows=3, picks=8):
    """Rock cutting drum with its axle along X: spiral rows of carbide picks in welded blocks, bolted end plates."""
    m = P.rod((-w/2, 0, 0), (w/2, 0, 0), r*.86, "darkmetal", 8)
    for s in (-1, 1):
        e = P.lathe([(r*.86, 0), (r*.86, r*.05), (r*.80, r*.07), (r*.42, r*.07), (r*.40, r*.16), (r*.26, r*.18), (0, r*.18)], CAST, 8)
        e.join(P.cyl(r*.15, r*.07, STEEL, 6).at(0, 0, r*.18))
        e.join(bolts(parts.round_about(r*.60, 8, r*.07), r*.055, r*.05))
        m.join(e.turned("y", 90*s).at(s*(w/2-r*.01), 0, 0))
    if not fine():
        return m
    k = r/.3
    for i in range(rows):
        for j in range(picks):
            g = P.box(.05*k, .07*k, .055*k, CAST, 0, (0, 0, r*.88)).join(P.cyl(.022*k, .040*k, STEEL, 6, r2=.018*k).turned("x", 28).at(0, -.012*k, r*.88+.022*k))
            g.join(P.cyl(.017*k, .042*k, STEEL, 6, r2=.006*k).turned("x", 28).at(0, -.030*k, r*.88+.055*k))
            m.join(g.turned("x", 360/picks*(j+i/rows)).at((i-(rows-1)/2)*w/rows, 0, 0))
    return m


# ------------------------------------------------------------------ beds, seats, kitchen
def bunk(length=1.95, w=.75, blanket=RUST, seed=1, drawers=0, rail=True, blind=()):
    """Made bed along Y with its head towards +Y, open towards +X, frame underside at 0.24 m. Stands on the origin.
    drawers: how many below, for a bed with no room under it. blind: those that are only a panel, behind a ladder."""
    m = Mesh()
    a, b, top = w/2, length/2, .345
    m.join(P.box(w-.03, length-.03, .02, STEEL, 0, (0, 0, top-.012)))
    for s in (-1, 1):
        m.join(P.box(.045, length, .10, YELLOW, .010, (s*(a-.0225), 0, top-.035))).join(P.box(w-.09, .045, .10, YELLOW, .010, (0, s*(b-.0225), top-.035)))
    h = top+.135
    if not fine():
        return m.join(P.box(w-.10, length-.10, .13, "cloth", 0, (0, 0, top+.065))).join(P.box(w-.08, length*.6, .03, blanket, 0, (0, -length*.16, h+.012)))
    m.join(pad(w-.10, length-.10, .135, "cloth", .045, mid=1, k=2).at(0, 0, top+.0675))
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6, 6)
    e, r = a-.050, .055                                          # edge of the mattress, its rounding
    def over(u, y, lift):                                        # u: metres across from the wall side, then down the open side
        flat = 2*e-r
        wave = .5+.5*math.sin(3.1*y+ph[0]+2.2*u)*math.cos(5.3*u+ph[1]-1.7*y)
        z = lift+.020*wave
        if u < flat:
            return (-e+u, y, h+z)
        t = min((u-flat)/r/1.4, math.pi/2)
        d = max(0, u-flat-r*1.4*math.pi/2)
        k = lift+.008+.007*math.sin(9*y+ph[2])*min(1, t)
        k = k+(z-k)*(1-min(1, t*1.4))
        return (e-r+(r+k)*math.sin(t), y+.010*math.sin(7*y+ph[3])*d/.1, h-r+(r+k)*math.cos(t)-d)
    us = np.r_[np.linspace(.015, 2*e-r, 7), 2*e-r+np.linspace(0, r*1.4*math.pi/2+.055, 7)[1:]]
    y0, y1 = -b+.055, b*.34
    def lay(ys, lift, mat, thick):
        m.join(cloth([[over(u, y, lift) for y in ys] for u in us], mat, thick))
    lay(np.linspace(y0, y1, 11), .012, blanket, .012)
    lay(np.linspace(y1-.16, y1+.030, 4), .025, CREAM, .013)       # sheet turned down over the blanket
    m.join(pad(w*.70, .36, .125, CREAM, .058, crown=.022, k=1 if LIGHT[0] else 2, mid=3).turned("z", float(rng.uniform(-5, 5))).at(0, b-.27, h+.052))
    if rail:                                                     # keeps the sleeper in
        m.join(P.tube([(a-.022, -b*.30, top), (a-.022, -b*.30, h+.20), (a-.022, b*.12, h+.20), (a-.022, b*.12, top)], .013, STEEL, 10, .05))
    for k in range(drawers):
        ln = length/drawers
        y = -b+ln*(k+.5)
        m.join(P.box(w-.06, ln-.03, .225, OLIVE, .004, (-.012, y, .118)))
        if k not in blind:
            m.join(drawer(ln-.035, .215, OLIVE).turned("z", 90).at(a-.042, y, .118))
    return m


def curtain(rail, w, h, mat=OLIVE, seed=1):
    """Curtain drawn back to the left of a rail along X. The rail is at z = 0, from x = 0 to `rail`; the cloth hangs down h."""
    m = P.rod((0, 0, 0), (rail, 0, 0), .010, STEEL, 8)
    for x in (0, rail):
        m.join(P.rod((x-.008, 0, 0), (x+.008, 0, 0), .022, STEEL, 8))
    rng = np.random.default_rng(seed)
    folds = max(3, round(w/.085))
    ph = float(rng.uniform(0, 6))
    n = folds*(4 if LIGHT[0] else 5) if fine() else folds*2
    g = [[(.02+w*(i/n)+.004*math.sin(9*z+i), (.015+.009*z)*math.sin(2*math.pi*folds*i/n+ph)*(1+.25*math.sin(i*.7)), -.024-(h-.024)*z)
          for z in ((0, .3, 1) if LIGHT[0] else (0, .12, .35, .65, 1))] for i in range(n+1)]
    m.join(cloth([row[::-1] for row in g], mat, .004, back=True))
    if fine():
        for i in range(folds+1):
            x = .02+w*i/folds
            m.join((P.lathe([(.019, -.004), (.019, .004), (.015, 0), (.019, -.004)], STEEL, 5, smooth=False) if LIGHT[0] else torus(.017, .0025, STEEL, 8, 3)).turned("y", 90).at(min(x, rail-.02), 0, -.008))
            if not LIGHT[0]:
                m.join(P.rod((min(x, rail-.02), 0, -.024), (min(x, rail-.02), 0, -.045), .003, STEEL, 6))
    return m


def mug(mat=CREAM):
    m = P.lathe([(0, 0), (.032, 0), (.036, .005), (.038, .085), (.036, .088), (.034, .085), (.032, .012), (0, .010)], mat, 8)
    return m.join(P.tube([(.036, 0, .072), (.062, 0, .070), (.062, 0, .026), (.035, 0, .022)], .0055, mat, 8, .018)) if fine() else m


def kettle(mat=RED):
    m = P.lathe([(0, 0), (.095, 0), (.102, .008), (.100, .05), (.080, .110), (.052, .135), (.048, .140), (.046, .148), (.020, .158), (0, .160)], mat, 8)
    m.join(P.lathe([(0, .158), (.012, .160), (.008, .168), (.014, .178), (0, .186)], BLACK, 8))
    m.join(P.lathe([(.024, 0), (.013, .085), (.010, .085), (.018, 0)], mat, 8).turned("y", 52).at(.066, 0, .062))
    return m.join(P.tube([(0, -.078, .105), (0, -.088, .215), (0, .088, .215), (0, .078, .105)], .008, BLACK, 10, .05))


def pan(r=.11, mat=CAST):
    m = P.lathe([(0, 0), (r*.92, 0), (r, .008), (r, .09), (r-.006, .09), (r-.008, .012), (0, .010)], mat, 8)
    return m.join(P.tube([(r-.004, 0, .075), (r+.05, 0, .085), (r+.17, 0, .085)], .009, BLACK, 10, .03))


def jar(r=.06, h=.18, mat=CREAM, lid=STEEL):
    """Storage tin with a clamped lid."""
    m = P.lathe([(0, 0), (r-.004, 0), (r, .004), (r, h-.03), (r-.006, h-.026)], mat, 8)
    m.join(P.lathe([(r+.003, h-.028), (r+.003, h-.008), (r-.004, h), (r*.3, h+.002), (0, h+.002)], lid, 8))
    if fine():
        m.join(P.lathe([(r+.001, h*.30), (r+.0025, h*.33), (r+.001, h*.36)], DARK, 8)) if not LIGHT[0] else None
        m.join(P.box(.016, .012, .05, STEEL, .002, (0, -r-.006, h-.032))).join(P.cyl(.012, .012, lid, 8).at(0, 0, h))
    return m


def aerial(h, r=.018):
    """Whip aerial on z = 0, a ball on its tip."""
    return P.rod((0, 0, 0), (0, 0, h), r, DARK, 8).join(P.lathe([(0, 0), (r*1.8, r*.9), (r*2.1, r*2), (r*1.8, r*3.1), (0, r*4)], DARK, 8).at(0, 0, h-r*.5))


def stool():
    """Round seat on a post bolted to the floor, 0.47 m high."""
    m = P.lathe([(.12, .43), (.165, .435), (.178, .452), (.172, .474), (.14, .484), (0, .478)], "leather", 8).join(P.cyl(.125, .02, STEEL, 8).at(0, 0, .415))
    m.join(P.cyl(.030, .42, STEEL, 8)).join(P.cyl(.095, .012, STEEL, 8, bevel=.003))
    m.join(P.lathe([(.05, .012), (.034, .035), (.030, .035)], STEEL, 8))
    return m.join(bolts([(.074*math.cos(a), .074*math.sin(a), .012) for a in np.arange(4)*math.pi/2+.6], .008, .007))


def basin(w=.40, d=.34, deep=.15, mat=STEEL):
    """Pressed sink. Its rim lies on z = 0; cut a hole a little smaller than w x d in the top."""
    a, b = P.rounded(w, d, .06), P.rounded(w-.05, d-.05, .045)
    c, e = P.rounded(w-.07, d-.07, .04), P.rounded(w-.13, d-.13, .03)
    m, n = Mesh(), len(a)
    v = [(x, y, z) for q, z in ((a, .0005), (a, .005), (b, .005), (c, -.02), (c, -deep+.03), (e, -deep)) for x, y in q]
    m.add(v, [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(5) for k in range(n)]+[tuple(range(5*n, 6*n))], mat, smooth=True)
    return m.join(P.lathe([(.030, 0), (.030, .004), (.020, .004), (.018, .001), (0, .001)], DARK, 8).at(0, 0, -deep))


def tap(h=.24, reach=.15):
    """Mixer tap on z = 0, spout towards -Y."""
    m = P.cyl(.026, .012, STEEL, 8, bevel=.003).join(P.cyl(.019, .07, STEEL, 8))
    m.join(P.tube([(0, 0, .06), (0, 0, h), (0, -reach, h), (0, -reach, h-.05)], .011, STEEL, 8, .06))
    m.join(P.rod((0, -reach, h-.065), (0, -reach, h-.045), .014, STEEL, 8))
    for s, c in ((-1, PIPEBLUE), (1, RED)):
        m.join(P.rod((s*.016, 0, .042), (s*.055, 0, .042), .007, STEEL, 10)).join(P.rod((s*.050, 0, .042), (s*.066, 0, .042), .014, c, 8))
    return m


def bunk_ladder(h=1.75, w=.34, mat=YELLOW):
    """Short ladder for a bunk, climbed from -Y."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.rod((s*w/2, 0, 0), (s*w/2, 0, h), .018, mat, 8)).join(P.box(.07, .07, .010, CAST, 0, (s*w/2, 0, .005)))
        for z in (.45, h-.35):
            m.join(P.box(.03, .055, .03, mat, 0, (s*w/2, .0275, z)))
    m.join(P.rod((-w/2, 0, h), (w/2, 0, h), .018, mat, 8))
    for k in range(int(h/.3)):
        m.join(P.rod((-w/2, 0, .21+.3*k), (w/2, 0, .21+.3*k), .015, BLACK, 7))
    return m


def hob(w=.52, d=.44):
    """Two-ring electric hob let into a worktop at z = 0, with knobs along its front (-Y)."""
    m = P.box(w, d, .012, BLACK, .004, (0, 0, .006))
    for x in (-w*.24, w*.24):
        for r in (.036, .070):
            m.join(torus(r, .0055, CAST, 8, 6).at(x, .035, .016))
        m.join(torus(.094, .004, STEEL, 8, 6).at(x, .035, .013))
        m.join(P.cyl(.018, .016, STEEL, 8, bevel=.003).at(x, -d/2+.045, .012)).join(P.box(.004, .016, .004, RED, 0, (x, -d/2+.050, .029)))
    for s in (-1, 1):                                            # rail that keeps pans on when the ship leans
        m.join(P.rod((s*(w/2-.012), -d/2+.09, .012), (s*(w/2-.012), -d/2+.09, .045), .005, STEEL, 8)).join(P.rod((s*(w/2-.012), d/2-.012, .012), (s*(w/2-.012), d/2-.012, .045), .005, STEEL, 8))
    return m.join(P.tube([(-w/2+.012, d/2-.012, .045), (-w/2+.012, -d/2+.09, .045), (w/2-.012, -d/2+.09, .045), (w/2-.012, d/2-.012, .045)], .005, STEEL, 8, .02))


def drawer(w, h, mat):
    """F.drawer(), or a plainer one on the ships that set_light()."""
    if not LIGHT[0]:
        return F.drawer(w, h, mat)
    m = P.box(w-.008, .018, h-.008, mat, 0, (0, -.009, 0))
    m.join(P.box(.12, .012, .010, DARK, 0, (0, -.040, h*.08)))
    for s in (-1, 1):
        m.join(P.box(.010, .026, .010, DARK, 0, (s*.052, -.027, h*.08)))
    return m.join(P.box(.066, .003, .037, STEEL, 0, (0, -.0195, h*.30))).join(P.box(.058, .001, .029, WHITE, 0, (0, -.0215, h*.30)))


def cupboards(w, h, n, mat=OLIVE, drawers=()):
    """Row of n doors w x h over all, facing -Y from y = 0, bottom at z = 0. drawers: which places get three drawers."""
    m, c = Mesh(), w/n
    for i in range(n):
        x = (i-(n-1)/2)*c
        if i in drawers:
            for k in range(3):
                m.join(drawer(c-.012, h/3-.006, mat).at(x, 0, h*(k+.5)/3))
            continue
        m.join(P.box(c-.014, .020, h-.012, mat, .004, (x, -.010, h/2))).join(P.box(c-.12, .006, h-.13, mat, .003, (x, -.0225, h/2)))
        if fine():
            m.join(front(grip()).turned("y", 90).at(x+c*.5-.045, -.020, h*.74))
            for z in (h*.15, h*.85):
                m.join(P.rod((x-c/2+.009, -.021, z-.025), (x-c/2+.009, -.021, z+.025), .006, STEEL, 8))
    return m


def toilet():
    """Steel toilet, its cistern's back on y = 0, facing -Y."""
    squash = np.diag([.82, 1.12, 1, 1.0])
    bowl = P.lathe([(.115, 0), (.120, .02), (.100, .10), (.115, .20), (.185, .33), (.200, .375), (.200, .392), (.160, .392), (.150, .36), (.095, .25), (0, .22)], WHITE, 8)
    m = bowl.moved(squash).at(0, -.42, 0)
    m.join(P.box(.20, .26, .43, WHITE, .02, (0, -.18, .22)))
    m.join(P.lathe([(.135, .396), (.150, .412), (.196, .412), (.204, .402), (.204, .394)], BLACK, 8).moved(squash).at(0, -.42, 0))
    lid = P.lathe([(0, 0), (.198, 0), (.204, .008), (.198, .016), (0, .018)], BLACK, 8).moved(squash)
    m.join(lid.turned("x", 80).at(0, -.215, .645))
    m.join(P.box(.40, .17, .36, WHITE, .025, (0, -.087, .61))).join(P.box(.42, .185, .035, WHITE, .012, (0, -.093, .80)))
    m.join(P.cyl(.026, .010, STEEL, 8, bevel=.002).at(0, -.09, .815))
    for x in (-.075, .075):
        m.join(P.rod((x-.02, -.205, .412), (x+.02, -.205, .412), .010, STEEL, 8))
    return m.join(P.tube([(.17, -.03, .44), (.17, -.03, .20), (.17, 0, .20)], .008, STEEL, 10, .03))


def shower(h=1.15):
    """Shower rail, hose, head and mixer on a wall at z = 0 facing +Z. The mixer is at y = 0, the head h above."""
    m = P.rod((-.09, 0, .045), (.09, 0, .045), .022, STEEL, 8)
    for s, c in ((-1, PIPEBLUE), (1, RED)):
        m.join(P.rod((s*.055, 0, 0), (s*.055, 0, .045), .014, STEEL, 8)).join(ring_end(.014).at(s*.055, 0, 0))
        m.join(P.rod((s*.09, 0, .045), (s*.125, 0, .045), .026, STEEL, 8)).join(P.rod((s*.125, 0, .045), (s*.129, 0, .045), .020, c, 8))
    m.join(P.rod((0, .25, .05), (0, h, .05), .010, STEEL, 8))
    for y in (.27, h-.02):
        m.join(P.rod((0, y, 0), (0, y, .05), .012, STEEL, 8))
        m.join(P.cyl(.024, .006, STEEL, 8).at(0, y, 0))
    m.join(P.box(.035, .05, .035, CAST, .008, (0, h-.10, .06)))
    m.join(P.rod((0, h-.16, .075), (0, h-.02, .125), .012, STEEL, 8))
    m.join(P.lathe([(.012, 0), (.045, .025), (.048, .036), (.044, .038), (0, .038)], STEEL, 8).turned("x", 60).at(0, h-.02, .125))
    return m.join(cable([(0, -.022, .045), (0, -.16, .06), (.10, -.30, .06), (.15, -.05, .055), (.06, h*.55, .07), (0, h-.16, .075)], .007, STEEL, 8))


def rubbish():
    """Pedal bin standing on the origin."""
    m = P.lathe([(.15, 0), (.155, .01), (.165, .42), (0, .42)], CAST, 8).join(P.lathe([(.172, .42), (.172, .445), (.15, .475), (0, .485)], PLATE, 8))
    return m.join(P.box(.07, .06, .012, BLACK, .004, (0, -.175, .03))).join(P.box(.05, .03, .02, BLACK, .004, (0, .165, .44)))


# ------------------------------------------------------------------ machines
def feet(places, size=.05, high=.03):
    """Bolted rubber mounts under a machine; their tops are at z = 0."""
    m = Mesh()
    for x, y in places:
        m.join(P.box(size*1.7, size, .008, CAST, .002, (x, y, .004-high))).join(P.cyl(size*.38, high-.008, BLACK, 8).at(x, y, .008-high))
        if fine():
            for s in (-1, 1):
                m.join(bolts([(x+s*size*.64, y, .008-high)], .007, .006))
    return m


def bottle(r, h, mat, band=YELLOW, valve_top=True):
    """Pressure bottle standing on z = 0, h to its shoulder's top."""
    m = P.lathe([(0, .004), (r*.86, 0), (r, r*.16), (r, h-r*.95), (r*.90, h-r*.45), (r*.62, h-r*.14), (r*.28, h), (0, h)], mat, 8)
    if fine():
        m.join(P.lathe([(r+.0005, h-r*1.5), (r+.002, h-r*1.48), (r+.002, h-r*1.22), (r+.0005, h-r*1.2)], band, 8))
    if valve_top:
        m.join(P.cyl(r*.24, r*.5, BRASS, 6).at(0, 0, h-.004)).join(P.cyl(r*.40, r*.16, RED, 8, bevel=.002).at(0, 0, h+r*.5))
    return m


def pump(r=.14, ln=.5, mat=PIPEBLUE):
    """Electric pump along X on its own feet: finned motor, coupling guard, snail-shaped casing. Feet on z = 0, shaft at 1.45 r.
    The inlet faces +X; the outlet goes straight up at x = 0.36 ln."""
    z, m = 1.45*r, Mesh()
    a, b, c = -ln*.5, ln*.08, ln*.36
    m.join(P.rod((a, 0, z), (b, 0, z), r*.74, mat, 8))
    for k in range(12 if fine() else 0):
        t = 2*math.pi*k/12
        m.join(P.box(b-a-r*.3, r*.05, r*.18, mat, 0, ((a+b)/2, 0, r*.80)).turned("x", math.degrees(t)).at(0, 0, z))
    m.join(P.lathe([(r*.80, 0), (r*.84, r*.05), (r*.80, r*.34), (r*.3, r*.40), (0, r*.40)], CAST, 8).turned("y", -90).at(a+r*.05, 0, z))
    for k in range(3 if fine() else 0):
        m.join(torus(r*(.2+.17*k), r*.022, STEEL, 8, 4 if LIGHT[0] else 6).turned("y", 90).at(a-r*.36, 0, z))
    m.join(P.box(ln*.22, r*.62, r*.34, CAST, .006, ((a+b)/2, 0, z+r*.92)))
    m.join(P.rod((b-r*.05, 0, z), (b+r*.10, 0, z), r*.86, CAST, 8)).join(P.rod((b, 0, z), (c, 0, z), r*.40, YELLOW, 8))
    n = (18 if LIGHT[0] else 24) if fine() else 12               # casing: a tube that swells round the shaft
    ring, rows = (8 if LIGHT[0] else 9) if fine() else 6, []
    for i in range(n+1):
        t = 2*math.pi*i/n
        w = r*(.20+.20*i/n)
        rows.append([(c+w*math.cos(u), (r*.62+w*(1+math.sin(u)))*math.cos(t), z+(r*.62+w*(1+math.sin(u)))*math.sin(t)) for u in np.linspace(0, 2*math.pi, ring, endpoint=False)])
    m.join(Mesh().add([p for q in rows for p in q], [(i*ring+(k+1) % ring, (i+1)*ring+(k+1) % ring, (i+1)*ring+k, i*ring+k) for i in range(n) for k in range(ring)], CAST, smooth=True))
    m.join(P.rod((c-r*.24, 0, z), (c+r*.24, 0, z), r*.72, CAST, 8))
    m.join(P.rod((c+r*.2, 0, z), (c+r*.72, 0, z), r*.36, CAST, 8)).join(ring_end(r*.36, True), P.between((c+r*.72, 0, z), (c, 0, z)))
    y = r*1.02
    m.join(P.rod((c, y, z), (c, y, z+r*1.35), r*.32, CAST, 8)).join(ring_end(r*.32, True), P.between((c, y, z+r*1.35), (c, y, z)))
    for x, w in (((a+b)/2, b-a), (c, r*.7)):
        m.join(P.box(w*.7, r*1.5, r*.12, CAST, .003, (x, 0, r*.06))).join(P.box(w*.5, r*.8, z-r*.5, CAST, .006, (x, 0, (z-r*.5)/2+.01)))
    if fine():
        m.join(bolts([(x, s*r*.62, r*.12) for x in (a+ln*.12, b-ln*.12, c) for s in (-1, 1)], .009, .008))
    return m


def reactor():
    m = P.lathe([(.12, 0), (.15, .012), (.15, .03), (.12, .05), (.165, .10), (.180, .16), (.180, .44)], RED, 8)
    m.join(P.lathe([(.180, .44), (.225, .44), (.225, .475), (.180, .475)], CAST, 8)).join(P.lathe([(.180, .478), (.225, .478), (.225, .513), (.180, .513)], CAST, 8))
    m.join(P.lathe([(.180, .513), (.172, .57), (.135, .625), (.07, .650), (0, .655)], RED, 8)).join(P.cyl(.052, .05, CAST, 8, bevel=.004).at(0, 0, .645))
    m.join(bolts(parts.round_about(.203, 16, .513), .011, .014))
    m.join(coil(.196, .042, 6, .013, COPPER, 20, 7).at(0, 0, .155))
    for z, s in ((.155, 1), (.407, -1)):                         # coil's ends run off to the cooling pipes
        m.join(P.tube([(.196, 0, z), (.196, -.07*s, z), (.300, -.07*s, z), (.300, -.07*s, 0)], .013, COPPER, 10, .025)).join(ring_end(.013).at(.300, -.07*s, 0))
    for a in (215, 325):                                         # sight glasses onto the glow
        g = P.lathe([(.034, 0), (.034, .034), (.024, .038), (.022, .022)], BRASS, 8).join(P.cyl(.023, .018, "lightamber", 8))
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.join(g, chain(T(.165*c, .165*s, .555), P.between((0, 0, 0), (c, s, .35))))
    for k in range(6):                                           # control rods
        c, s = math.cos(k*math.pi/3), math.sin(k*math.pi/3)
        m.join(P.cyl(.012, .055, STEEL, 8).at(.095*c, .095*s, .628)).join(P.cyl(.017, .022, BLACK, 8).at(.095*c, .095*s, .680))
        m.join(cable([(.095*c, .095*s, .70), (.08*c, .08*s, .735), (.03*c, .03*s+.07, .73), (-.28, .14+.012*k, .60), (-.29, .14+.012*k, .40)], .005, (HOSE, RED, YELLOW)[k % 3], 6))
    m.join(P.box(.10, .16, .38, DARK, .008, (-.29, .13, .21))).join(front(switches(1, 4, .05, 3)).at(-.29, .049, .26))
    return m.join(pipe([(-.05, .10, .655), (-.05, .20, .655), (.22, .20, .655), (.22, .20, 0)], .022, LAG, flange=1))


def cooler():
    m = Mesh()
    for x in (-.31, .31):
        m.join(P.cyl(.045, .60, PIPEBLUE, 8, bevel=.01).at(x, .06, .04)).join(P.tube([(x, .06, .62), (x, .06, .69), (x, .19, .69)], .024, STEEL, 8, .035)).join(ring_end(.024, True).at(x, .06, .64))
        m.join(P.box(.10, .16, .04, CAST, .004, (x, .06, .02)))
    for k in range(9):                                           # tubes and the fins they run through
        m.join(P.rod((-.29, .06, .10+.06*k), (.29, .06, .10+.06*k), .011, COPPER, 10))
    for k in range(26):
        m.join(P.box(.0025, .13, .52, STEEL, 0, (-.255+.51*k/25, .06, .34)))
    for x in (-.135, .135):                                      # two fans pull air through
        f = P.lathe([(.128, 0), (.128, .07), (.120, .07), (.118, .0)], DARK, 8)
        f.join(P.cyl(.034, .05, DARK, 8, bevel=.006).at(0, 0, .008))
        for k in range(7):
            b = P.box(.082, .050, .003, YELLOW, 0, (.073, 0, 0)).turned("x", 32).at(0, 0, .032).turned("z", k*360/7)
            f.join(b)
        for r in (.045, .072, .099, .124):
            f.join(torus(r, .0025, STEEL, 8, 5).at(0, 0, .074))
        for k in range(4):
            f.join(P.rod((.124*math.cos(k*math.pi/2+.4), .124*math.sin(k*math.pi/2+.4), .0765), (0, 0, .0765), .0028, STEEL, 6))
        m.join(front(f).at(x, -.04, .46))
        m.join(cable([(x, -.02, .33), (x*.9, -.06, .25), (0, -.10, .20)], .006, HOSE, 7))
    m.join(P.box(.56, .012, .27, CAST, .004, (0, -.015, .19))).join(front(junction(.16, .17, PIPEBLUE)).at(0, -.021, .175))
    m.join(front(gauges(1, .05, (150,))).at(.19, -.021, .19)).join(valve(.022, .05).turned("x", 90).at(-.20, -.075, .17))
    m.join(P.tube([(-.31, .03, .17), (-.31, -.075, .17), (-.08, -.075, .17)], .022, PIPEBLUE, 8, .04)).join(P.tube([(-.155, -.075, .17), (-.11, -.075, .17), (-.11, -.075, .02), (-.11, -.075, 0)], .022, PIPEBLUE, 8, .03))
    return m


def shield():
    m = P.box(.62, .34, .05, CAST, .006, (0, 0, .025))
    for i in range(3):
        z = .20+.20*i
        c = torus(.165, .042, COPPER, 8, 8)
        for k in range(8 if fine() else 0):                     # tape wound round each ring
            a = 2*math.pi*k/8
            c.join(torus(.0435, .0035, DARK, 8, 4).turned("x", 90).at(.165).turned("z", math.degrees(a)))
        m.join(c.at(0, 0, z))
        for k in range(4):                                       # ribbed insulators
            a = math.pi/4+k*math.pi/2
            prof = [(.014, 0)]+[(r, .155*(j+.5)/7) for j, r in enumerate((.022, .013)*3+(.022,))]+[(.014, .155)]
            m.join(P.lathe(prof, WHITE, 9).at(.215*math.cos(a), .215*math.sin(a), z-.18+(0 if i else .035)))
            m.join(P.box(.085, .03, .012, STEEL, .002, (.190, 0, 0)).turned("z", 45+90*k).at(0, 0, z-.018))
    m.join(P.cyl(.05, .62, DARK, 8, bevel=.008).at(0, 0, .05)).join(P.cyl(.075, .03, CAST, 8, bevel=.004).at(0, 0, .67))
    for i, y in enumerate((-.05, 0, .05)):                       # busbars to each ring
        m.join(P.tube([(.165+.03, y, .20+.20*i), (.275+.018*i, y, .20+.20*i), (.275+.018*i, y, .05)], .009, COPPER, 6, .012))
    m.join(front(switches(2, 5, .05, 7)).at(-.29, -.10, .30)).join(P.box(.12, .12, .46, DARK, .006, (-.29, -.035, .28)))
    return m.join(cable([(-.29, 0, .51), (-.27, .02, .62), (-.10, .02, .72), (0, 0, .69)], .010, HOSE, 8))


def long_drive():
    m = Mesh()
    z = .42
    for s in (-1, 1):
        e = P.lathe([(0, 0), (.19, 0), (.19, .03), (.075, .03), (.072, .045), (.055, .045), (.052, .03), (0, .03)], CAST, 8)
        e.join(bolts(parts.round_about(.165, 10, .03), .011, .012))
        m.join(e.turned("y", 90*s).at(s*.27, 0, z))
        m.join(P.box(.05, .30, .26, YELLOW, .006, (s*.27, 0, .13)))
    m.join(P.rod((-.27, 0, z), (.27, 0, z), .125, DARK, 8))
    for i in range(4):                                           # four copper windings
        x = -.195+.13*i
        m.join(windings(.142, .096, 8, COPPER).turned("y", 90).at(x-.048, 0, z))
        for s in (-1, 1):
            m.join(P.lathe([(.125, -.004), (.168, -.004), (.168, .004), (.125, .004)], BLACK, 8).turned("y", 90).at(x+s*.056, 0, z))
        m.join(P.box(.045, .03, .025, BLACK, .003, (x, -.10, z+.135))).join(P.cyl(.009, .02, BRASS, 6).at(x, -.10, z+.147))
        m.join(cable([(x, -.10, z+.165), (x+.01, -.07, z+.235), (x*.5, .06, z+.26), (0, .13, z+.20)], .007, (RED, HOSE)[i % 2], 7))
    m.join(P.box(.24, .10, .16, DARK, .008, (0, .15, z+.14)))
    for i in range(5):                                           # capacitors with straps
        x = -.18+.09*i
        m.join(P.cyl(.037, .17, PIPEBLUE, 8, bevel=.005).at(x, -.09, .015)).join(P.cyl(.007, .018, BRASS, 6).at(x-.014, -.09, .185)).join(P.cyl(.007, .018, BRASS, 6).at(x+.014, -.09, .185))
    m.join(P.box(.44, .012, .022, STEEL, .003, (0, -.133, .11))).join(P.box(.40, .010, .006, COPPER, 0, (0, -.09, .205)))
    m.join(P.box(.46, .28, .015, CAST, .003, (0, 0, .0075)))
    return m.join(P.lathe([(.030, 0), (.045, .012), (.045, .03), (.020, .045), (0, .045)], "lightamber", 8).turned("y", 90).at(.30, 0, z))


def air_plant():
    m = P.box(.66, .36, .05, CAST, .006, (0, 0, .025))
    for i, c in enumerate((WHITE, WHITE, OLIVE)):                # three filter columns
        x = -.23+.17*i
        m.join(P.cyl(.070, .44, c, 8, bevel=.006).at(x, .06, .05))
        for z in (.05, .455):
            m.join(P.lathe([(.070, 0), (.080, .004), (.080, .030), (.070, .034)], STEEL, 8).at(x, .06, z))
        m.join(P.lathe([(.078, .49), (.078, .515), (.045, .545), (0, .548)], DARK, 8).at(x, .06, 0))
        m.join(P.box(.028, .008, .28, "glassclear", 0, (x, -.012, .27))).join(P.box(.020, .004, .10+.06*i, pal("#6F8F8A", .3), 0, (x, -.0135, .18+.03*i)))
        m.join(P.box(.038, .005, .29, STEEL, .002, (x, -.0095, .27)))
        m.join(P.tube([(x, .06, .54), (x, .06, .625), (x+.17, .06, .625), (x+.17, .06, .54)] if i < 2 else [(x, .06, .54), (x, .06, .625), (x+.16, .06, .625), (x+.16, .06, .47)], .022, STEEL, 8, .035))
    b = P.lathe([(.055, 0), (.105, .01), (.115, .03), (.115, .11), (.105, .13), (.055, .14)], PIPEBLUE, 8).join(P.cyl(.05, .20, DARK, 8, bevel=.008).at(0, 0, .0))
    m.join(front(b).at(.24, .02, .19)).join(P.box(.17, .16, .07, CAST, .006, (.24, -.04, .085)))
    m.join(P.cyl(.045, .20, STEEL, 8).at(.25, .02, .28)).join(ring_end(.045, True).at(.25, .02, .47))
    p = [(.25, .02, .47), (.27, -.02, .60), (.14, -.12, .68), (-.10, -.13, .62), (-.26, -.13, .46), (-.27, -.12, .10), (-.27, -.11, .05)]
    m.join(cable(p, .026, pal("#8C8778", .8), 12, 9))
    return m.join(front(gauges(1, .045, (120,))).at(.06, -.125, .16)).join(P.box(.13, .10, .16, DARK, .006, (.06, -.075, .13)))


def scanner():
    m = Mesh()
    for s in (-1, 1):
        m.join(P.box(.02, .34, .72, CAST, .003, (s*.32, 0, .36)))
    for i in range(4):
        z, w = .09+.165*i, .60
        m.join(P.box(w, .32, .145, DARK, .006, (0, .005, z)))
        m.join(P.box(w+.02, .012, .150, OLIVE if i % 2 else CAST, .003, (0, -.161, z)))
        f = Mesh()
        if i == 0:
            f.join(louvre(.26, .11).at(-.13)).join(P.cyl(.035, .02, BLACK, 8, bevel=.003).at(.12)).join(P.box(.006, .03, .004, WHITE, 0, (.12, .012, .022)))
        elif i == 1:
            f.join(switches(5, 2, .045, 4).at(-.12)).join(P.ring(P.rounded(.18, .115, .02), P.rounded(.15, .085, .012), 0, .014, BLACK).at(.16))
            f.join(P.box(.155, .09, .003, pal("#0E2A1C", .2), 0, (.16, 0, .002)))
            f.join(P.tube([(.09+.14*t, .024*math.sin(9*t)*math.exp(-((t-.5)*3)**2)-.004, .005) for t in np.linspace(0, 1, 36)], .0015, "lightgreen", 5))
        elif i == 2:
            for k in range(6):
                f.join(P.cyl(.020, .012, STEEL, 6).at(-.23+.075*k)).join(P.cyl(.012, .026, BRASS, 8).at(-.23+.075*k))
            f.join(gauges(1, .042, (70,)).at(.24))
        else:
            for k in range(4):
                f.join(P.cyl(.026, .022, BLACK, 8, bevel=.003).at(-.22+.085*k)).join(P.box(.004, .020, .003, WHITE, 0, (-.22+.085*k, .010, .0235)))
            f.join(quads([(.11, -.03+.02*k, .24, -.02+.02*k) for k in range(4)], .001, SLOT))
        m.join(front(f).at(0, -.167, z))
        for s in (-1, 1):
            m.join(front(grip(.09, .006, .03)).turned("y", 90).at(s*.292, -.167, z))
    for k in range(3):                                           # patch leads between two of the units
        m.join(cable([(-.23+.15*k, -.193, .42), (-.225+.15*k, -.25, .40), (-.20+.13*k, -.26, .30), (-.21+.045*k, -.215, .265)], .006, (RED, YELLOW, HOSE)[k], 7))
    return m


def engines():
    m = P.box(.68, .38, .03, CAST, .005, (0, 0, .015))
    for s, c in ((-1, PIPEBLUE), (1, RED)):
        p = pump(.105, .36, c).turned("z", 90).mirrored() if s < 0 else pump(.105, .36, c).turned("z", 90)
        m.join(p.at(s*.17, -.02, .03))
    y = -.02+.36*.36
    for s in (-1, 1):
        x = s*.17-s*.107
        m.join(P.tube([(x, y, .30), (x, y, .52), (x, -.02, .62)], .032, STEEL, 8, .05))
        m.join(valve(.032, .06, RED if s > 0 else YELLOW).turned("y", 90).turned("z", -90).at(x, y, .43))
    m.join(P.rod((-.26, -.02, .64), (.26, -.02, .64), .055, CAST, 8))
    for s in (-1, 1):
        m.join(ring_end(.055, True), P.between((s*.26, -.02, .64), (0, -.02, .64))).join(P.rod((s*.24, -.02, .64), (s*.275, -.02, .64), .054, CAST, 8))
        m.join(P.box(.035, .05, .60, YELLOW, .004, (s*.22, .17, .33))).join(P.box(.035, .20, .025, YELLOW, .003, (s*.22, .09, .575)))
    m.join(front(gauges(2, .042, (60, 160))).at(0, -.075, .66))
    return m.join(cable([(-.17, -.10, .30), (-.12, -.17, .34), (.10, -.17, .34), (.17, -.10, .30)], .008, HOSE, 8))


def tanks():
    m = Mesh()
    for i in range(4):
        x = -.255+.17*i
        m.join(bottle(.075, .56, (LAG, PIPEBLUE)[i % 2]).at(x, .05, .02))
        m.join(P.tube([(x, .03, .575), (x, -.09, .575), (x, -.09, .655)], .008, COPPER, 10, .02)).join(P.cyl(.016, .025, BRASS, 6).at(x, -.09, .615))
    for z in (.17, .43):                                         # straps round the bottles onto a back rail
        m.join(P.box(.68, .02, .04, CAST, .003, (0, .135, z)))
        for i in range(4):
            x = -.255+.17*i
            m.join(P.tube([(x+.084*math.cos(a), .05+.084*math.sin(a), z) for a in np.linspace(0, -math.pi, 14)], .006, STEEL, 6))
            for s in (-1, 1):
                m.join(P.box(.012, .09, .03, STEEL, .002, (x+s*.080, .09, z)))
            m.join(P.box(.026, .018, .036, DARK, .003, (x, -.040, z)))
    m.join(P.rod((-.33, -.09, .67), (.33, -.09, .67), .026, STEEL, 8))
    for s in (-1, 1):
        m.join(P.rod((s*.33, -.09, .67), (s*.35, -.09, .67), .034, CAST, 6)).join(P.box(.025, .20, .02, CAST, .003, (s*.325, .03, .64)))
        m.join(P.box(.03, .02, .66, CAST, .003, (s*.325, .135, .33)))
    m.join(P.box(.70, .30, .02, CAST, .004, (0, .03, .01)))
    m.join(P.tube([(.29, -.09, .67), (.29, -.09, .02)], .014, STEEL, 8)).join(ring_end(.014).at(.29, -.09, .02))
    m.join(valve(.014, .045).turned("y", 90).turned("z", -90).at(.29, -.09, .30))
    return m.join(front(gauges(2, .040, (200, 95))).at(-.08, -.112, .665))


MACHINES = dict(reactor=reactor, cooler=cooler, shield=shield, long_drive=long_drive, air_plant=air_plant, scanner=scanner, engines=engines, tanks=tanks)


# ------------------------------------------------------------------ arms, controls, rocks, books
def ram(a, b, r, out=.5, mat=YELLOW, across=(1, 0, 0)):
    """Hydraulic cylinder from pin a to pin b: barrel, gland, bright rod, an eye and a pin at each end.
    out: share of the length that is rod. across: the way the pins run."""
    ln = float(np.linalg.norm(np.subtract(b, a)))
    f = P.between(a, b)
    z = ln*(1-out)
    m = P.lathe([(0, r*1.2), (r, r*1.2), (r, z-r*1.0), (r*1.16, z-r*1.0), (r*1.16, z), (r*.55, z+r*.1), (0, z+r*.1)], mat, 8)
    m.join(P.cyl(r*.52, ln-z-r*.8, STEEL, 8).at(0, 0, z))
    d = np.linalg.inv(f)[:3, :3] @ np.asarray(across, float)
    turn = rot("z", math.degrees(math.atan2(d[1], d[0])))
    for q in (0, ln):
        e = P.rod((-r*.75, 0, 0), (r*.75, 0, 0), r*1.05, CAST, 8).join(P.rod((-r*1.5, 0, 0), (r*1.5, 0, 0), r*.5, STEEL, 8))
        e.join(P.box(r*1.3, r*1.3, r*1.1, CAST, r*.1, (0, 0, r*.7 if not q else -r*.7)))
        m.join(e, T(0, 0, q) @ turn)
    if fine():
        for q in (r*1.9, z-r*1.7):                               # ports
            m.join(P.rod((0, -r*.9, q), (0, -r*1.45, q), r*.24, BRASS, 6), turn)
        m.join(P.tube([(0, -r*1.4, r*1.9), (0, -r*1.75, r*1.9), (0, -r*1.75, z-r*1.7), (0, -r*1.4, z-r*1.7)], r*.13, STEEL, 9, r*.3), turn)
    return m.moved(f)


def knuckle(r, w, mat=CAST):
    """Arm joint: fat pin along X with bolted caps, w wide over all."""
    m = P.rod((-w/2+r*.12, 0, 0), (w/2-r*.12, 0, 0), r*.9, mat, 8)
    for s in (-1, 1):
        c = P.lathe([(0, 0), (r, 0), (r, r*.10), (r*.92, r*.16), (r*.45, r*.16), (r*.42, r*.24), (0, r*.24)], mat, 8)
        c.join(bolts(parts.round_about(r*.70, 8, r*.16), r*.075, r*.07))
        m.join(c.turned("y", 90*s).at(s*(w/2-r*.24), 0, 0))
    return m


def stick(h=.6, lean=0):
    """Control stick on z = 0: bolted foot, rubber boot, shaft and a shaped grip with trigger and thumb button."""
    m = P.cyl(.075, .012, CAST, 8, bevel=.003).join(bolts(parts.round_about(.062, 6, .012), .006, .005))
    m.join(P.lathe([(.060, .012)]+[(.055-.0045*k+(.006 if k % 2 else -.004), .02+.011*k) for k in range(8)]+[(.012, .105)], BLACK, 8))
    s = P.cyl(.011, h-.12, STEEL, 8).at(0, 0, .06)
    g = P.lathe([(0, 0), (.018, .002), (.020, .015), (.016, .040), (.018, .065), (.016, .090), (.020, .112), (.023, .128), (.018, .140), (0, .143)], BLACK, 8)
    g.join(P.box(.010, .020, .028, RED, .003, (0, .020, .100))).join(P.cyl(.007, .008, RED, 8).at(0, -.004, .140))
    return m.join(s.join(g.at(0, 0, h-.143)).turned("x", lean))


def pedal():
    """Rudder pedal hung on an arm from a hinge bracket on the floor, facing -Y."""
    m = P.box(.10, .12, .012, CAST, .003, (0, 0, .006)).join(P.rod((-.045, .02, .035), (.045, .02, .035), .010, STEEL, 8))
    for s in (-1, 1):
        m.join(P.box(.012, .05, .05, CAST, .003, (s*.038, .02, .03)))
    g = P.box(.022, .022, .10, CAST, .003, (0, 0, .05)).join(P.box(.115, .016, .17, CAST, .006, (0, 0, .165)))
    for k in range(6):
        g.join(P.box(.10, .010, .012, BLACK, .002, (0, -.011, .10+.026*k)))
    return m.join(g.turned("x", -30).at(0, .02, .035))


def rung(w=.42, out=.13, r=.018, mat=YELLOW):
    """One staple of a wall ladder: bolted feet on z = 0, bar along X standing `out` clear."""
    m = P.tube([(-w/2, 0, 0), (-w/2, 0, out), (w/2, 0, out), (w/2, 0, 0)], r, mat, 10, .035)
    for s in (-1, 1):
        m.join(P.box(.07, .07, .010, mat, .003, (s*w/2, 0, .004)))
        if fine():
            m.join(bolts([(s*w/2+a, b, .009) for a, b in ((-.024, .024), (.024, -.024))], .007, .006))
    return m


def rock(r, seed, mat, split=1):
    """Broken stone of radius about r, sitting round the origin: a ball knocked flat on several sides."""
    rng = np.random.default_rng(seed)
    g = (1+5**.5)/2
    v = [np.array(p, float)/np.linalg.norm(p) for p in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(split):
        seen, out = {}, []
        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in seen:
                q = v[a]+v[b]
                v.append(q/np.linalg.norm(q))
                seen[k] = len(v)-1
            return seen[k]
        for a, b, c in f:
            x, y, z = mid(a, b), mid(b, c), mid(c, a)
            out += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = out
    p = np.array(v)*rng.uniform(.75, 1.1, 3)*(1+rng.normal(0, .05, (len(v), 1)))
    for _ in range(7):
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        over = np.maximum(p @ n-rng.uniform(.55, .85), 0)
        p -= over[:, None]*n
    return Mesh().add(p*r, f, mat)


def books(n=5, seed=1, colors=("#7A3B2A", "#35506A", "#5D6146", "#8A6A28", "#3E3A36")):
    """Row of books standing on z = 0 along +X from x = 0, backs to the reader at -Y, leaves showing on top, the last one leaning."""
    rng, m, x = np.random.default_rng(seed), Mesh(), 0
    for i in range(n):
        w, d, h = rng.uniform(.022, .05), rng.uniform(.14, .17), rng.uniform(.19, .24)
        c = pal(colors[int(rng.integers(len(colors)))], .75)
        b = P.box(w-.006, d-.008, h-.010, WHITE, 0, (w/2, .004, h/2))
        for s in (.0015, w-.0015):
            b.join(P.box(.003, d, h, c, .0008, (s, 0, h/2)))
        b.join(P.lathe([(w/2, 0), (w/2, h)], c, 8, arc=180).turned("z", 180).at(w/2, -d/2, 0) if fine() else P.box(w, .003, h, c, 0, (w/2, -d/2, h/2)))
        for z in ((h*.18, h*.80) if fine() else ()):
            b.join(P.lathe([(w/2+.0008, 0), (w/2+.0008, .004)], YELLOW, 8, arc=180).turned("z", 180).at(w/2, -d/2, z))
        if i == n-1 and n > 2:
            b = b.turned("y", -11).at(.045, 0, .0005)
        m.join(b.at(x, d/2, 0))
        x += w+.002
    return m


def back(m):
    """Take something drawn on z = 0 facing +Z and stand it up facing +Y."""
    return front(m).turned("z", 180)


def on_side(m, side):
    """Take something drawn on z = 0 facing +Z and stand it on a side wall: side 1 faces +X, -1 faces -X."""
    return front(m).turned("z", 90*side)


# ------------------------------------------------------------------ workshop and washroom
def workbench(ln=3.6, d=.75, h=.98):
    """Steel bench with a thick wooden top, drawers and a lower shelf. Back on y = 0, facing -Y, middle at x = 0."""
    m = P.box(ln+.04, d+.05, .06, "wood", .010, (0, -d/2, h-.03))
    for x in (-ln/2+.05, -ln/6, ln/6, ln/2-.05):
        for y in (-d+.05, -.05):
            m.join(P.box(.07, .07, h-.07, YELLOW, .006, (x, y, (h-.06)/2+.005))).join(P.box(.11, .11, .012, CAST, .002, (x, y, .006)))
    for y in (-d+.05, -.05):
        m.join(P.box(ln-.1, .045, .06, YELLOW, .005, (0, y, h-.092)))
    m.join(P.box(ln-.1, d-.1, .03, CAST, .004, (0, -d/2, .20)))
    w = ln/3-.10
    m.join(P.box(w, d-.12, .58, OLIVE, .004, (0, -d/2+.02, .535)))
    for k in range(3):
        m.join(drawer(w-.01, .185, OLIVE).at(0, -d+.08, .335+.192*k))
    return m


def grinder():
    """Bench grinder on its cast pedestal, standing on the origin, facing -Y."""
    m = P.lathe([(.20, 0), (.20, .03), (.13, .06), (.075, .12), (.062, .30), (.062, .74), (.10, .80), (.10, .82), (0, .82)], CAST, 8)
    m.join(bolts([(.165*math.cos(a), .165*math.sin(a), .045) for a in (.8, 2.4, 3.9, 5.5)], .014, .012))
    m.join(P.rod((-.13, 0, .92), (.13, 0, .92), .095, PIPEBLUE, 8)).join(P.box(.14, .16, .05, PIPEBLUE, .008, (0, 0, .835)))
    for s in (-1, 1):
        m.join(P.rod((s*.12, 0, .92), (s*.17, 0, .92), .06, CAST, 8)).join(P.rod((s*.19, 0, .92), (s*.235, 0, .92), .098, pal("#6D7480" if s > 0 else "#8A7C6C", .95), 34))
        m.join(P.rod((s*.235, 0, .92), (s*.255, 0, .92), .030, STEEL, 8)).join(P.rod((s*.25, 0, .92), (s*.272, 0, .92), .014, STEEL, 6))
        g = P.lathe([(.104, 0), (.118, 0), (.118, .075), (.104, .075), (.104, 0)], CAST, 8, arc=250).turned("y", 90).turned("x", -35)
        m.join(g.at(s*.2125-.0375, 0, .92)).join(P.rod((s*.168, 0, .92), (s*.177, 0, .92), .117, CAST, 14))
        m.join(P.box(.075, .06, .012, STEEL, .003, (s*.2125, -.135, .90))).join(P.box(.024, .10, .02, CAST, .003, (s*.172, -.10, .888)))
        m.join(P.box(.085, .004, .07, "glassclear", 0).turned("x", 35).at(s*.2125, -.13, 1.06)).join(P.rod((s*.178, -.05, .99), (s*.178, -.13, 1.055), .007, STEEL, 6))
    m.join(front(P.box(.07, .09, .02, DARK, .004, (0, 0, .01)).join(P.cyl(.014, .012, RED, 8).at(0, -.02, .02)).join(P.cyl(.014, .012, pal("#3C7A4A"), 16).at(0, .02, .02))).at(0, -.060, .66))
    return m.join(cable([(0, .06, .84), (0, .15, .70), (0, .17, .25), (0, .23, .03), (0, .27, .03)], .010, HOSE, 8)).join(P.box(.09, .07, .06, CAST, .006, (0, .30, .03)))


def cradle(r=.3, w=.34, h=.46):
    """Pair of steel stands that carry a drill_head() by its axle ends, h from the shelf to the axle."""
    m = Mesh()
    for s in (-1, 1):
        x = s*(w/2+r*.13)
        m.join(P.slab([(-.13, 0), (.13, 0), (.05, h), (-.05, h)], -.011, .011, YELLOW).moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        m.join(P.lathe([(r*.26, -.018), (r*.36, -.018), (r*.36, .018), (r*.26, .018), (r*.26, -.018)], CAST, 8).turned("y", 90).at(x, 0, h))
        m.join(P.box(.09, .30, .012, YELLOW, .002, (x+s*.02, 0, .006))).join(bolts([(x+s*.045, y, .012) for y in (-.11, .11)], .010, .009))
    return m


def hoist(drop=.55):
    """Chain hoist on its trolley, hanging from a beam whose underside is at z = 0; the beam runs along Y, 0.14 m wide."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.box(.014, .26, .20, CAST, .004, (s*.092, 0, .02)))
        for y in (-.08, .08):
            m.join(P.rod((s*.070, y, .035), (s*.115, y, .035), .034, STEEL, 8))
    m.join(P.box(.198, .05, .04, CAST, .004, (0, 0, -.045))).join(P.rod((-.20, 0, -.17), (.20, 0, -.17), .085, RED, 8))
    for s in (-1, 1):
        m.join(P.rod((s*.20, 0, -.17), (s*.225, 0, -.17), .092, CAST, 8))
    m.join(P.box(.05, .05, .08, CAST, .004, (0, 0, -.085)))
    n = int(drop/.044) if fine() else 0
    for k in range(n):                                           # chain, link by link
        if LIGHT[0]:
            l = P.ring([(-.015, -.018), (-.006, -.028), (.006, -.028), (.015, -.018), (.015, .018), (.006, .028), (-.006, .028), (-.015, .018)],
                       [(-.007, -.015), (-.003, -.020), (.003, -.020), (.007, -.015), (.007, .015), (.003, .020), (-.003, .020), (-.007, .015)], -.004, .004, STEEL).turned("x", 90)
        else:
            l = P.tube([(.011*math.cos(a), 0, .024*math.sin(a)) for a in np.linspace(0, 2*math.pi, 10)], .0042, STEEL, 5)
        m.join(l.turned("z", 90*(k % 2)).at(0, 0, -.265-.040*k))
    z = -.265-.040*n
    m.join(P.box(.06, .07, .10, YELLOW, .012, (0, 0, z-.04)))
    a = np.radians(np.linspace(100, -150, 14))
    m.join(P.tube([(0, 0, z-.08)]+[(.045*math.cos(t), 0, z-.165+.045*math.sin(t)) for t in a], .014, STEEL, 8))
    m.join(cable([(.16, 0, -.25), (.20, .03, -.55), (.20, .05, -.80)], .008, HOSE, 8)).join(P.box(.055, .04, .15, YELLOW, .010, (.20, .05, -.87)))
    for k, c in enumerate((RED, BLACK, BLACK)):
        m.join(P.rod((.20, .030, -.825-.035*k), (.20, .022, -.825-.035*k), .011, c, 8))
    return m


def worktop(w, d, hole=None, mat=STEEL, thick=.035):
    """Counter top, its top face on z = 0, back on y = 0, middle at x = 0. hole: (x, y, w, d) for a basin()."""
    if not hole or not fine():
        return P.box(w, d, thick, mat, .006, (0, -d/2, -thick/2))
    o = [(-w/2, -d), (w/2, -d), (w/2, 0), (-w/2, 0)]
    x, y, a, b = hole
    h = [(x+p, y+q) for p, q in P.rounded(a, b, .05)]
    m = P.sheet(o, [h], 0, mat).join(P.sheet(o, [h], -thick, mat).flipped())
    v = [(*p, z) for z in (-thick, 0) for p in o]
    return m.join(Mesh().add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k) for k in range(4)], mat))


def towel(w=.5, h=.55, mat=RUST, rail=.62):
    """Towel over a rail on a wall at z = 0 facing +Z; the rail is at y = 0."""
    m = P.tube([(-rail/2, 0, 0), (-rail/2, 0, .075), (rail/2, 0, .075), (rail/2, 0, 0)], .010, STEEL, 8, .025)
    for s in (-1, 1):
        m.join(P.cyl(.024, .008, STEEL, 8).at(s*rail/2, 0, 0))
    r = .014
    path = [(-h*.7*(1-t), .075-r) for t in np.linspace(0, 1, 4)]+[(r*math.sin(a), .075-r*math.cos(a)) for a in np.linspace(.4, math.pi-.4, 5)]+[(-h*t, .075+r) for t in np.linspace(0, 1, 5)]
    xs = np.linspace(-w/2, w/2, 12)
    g = [[(x*(1-.05*max(0, -y)/h), y, z+(.006*math.sin(x*42)*min(1, -y*6) if y < 0 else 0)*(1 if z > .075 else -.4)) for x in xs] for y, z in path]
    return m.join(cloth([list(r_) for r_ in np.transpose(np.array(g), (1, 0, 2))], mat, .007, back=True))


def dish(r=.12, mat=WHITE):
    return P.lathe([(0, 0), (r*.6, 0), (r, r*.16), (r*.98, r*.19), (r*.58, .006), (0, .006)], mat, 8)


def seat():
    """F.seat() for the crew behind the pilot: the same chair with a third of the triangles."""
    m = pad(.36, .47, .10, "canvas", .035, .012, .015, 1 if LIGHT[0] else 2, 3).at(0, .03, .47)
    for s in (-1, 1):
        m.join(pad(.10, .47, .13, "leather", .04, mid=1).turned("y", s*-12).at(s*.215, .03, .485))
    m.join(P.box(.50, .50, .035, "darkmetal", .012, (0, .02, .405)))
    b = chain(T(0, -.235, .54), rot("x", 10))
    m.join(P.box(.50, .03, .80, "darkmetal", .012, (0, -.075, .38)), b).join(pad(.34, .10, .70, "canvas", .04, mid=1).at(0, 0, .36), b)
    m.join(pad(.30, .10, .19, "leather", .042, mid=1).at(0, .005, .87), b)
    for s in (-1, 1):
        m.join(pad(.10, .13, .70, "leather", .045, mid=1).turned("z", s*18).at(s*.205, .01, .37), b)
        m.join(P.rod((s*.075, -.055, .70), (s*.075, -.03, .87), .009, STEEL, 8), b)
        m.join(P.tube([(s*.265, -.16, .41), (s*.315, -.16, .46), (s*.315, -.14, .655)], .013, "darkmetal", 9, .04)).join(pad(.065, .33, .045, "leather", .02, k=1, mid=1).at(s*.315, 0, .675))
        m.join(P.box(.05, .56, .022, "darkmetal", 0, (s*.17, 0, .011)))
        m.join(P.rod((s*.17, .17, .03), (s*.17, -.15, .39), .015, "darkmetal", 9)).join(P.rod((s*.145, -.17, .03), (s*.145, .15, .39), .015, "darkmetal", 9))
        if fine():
            m.join(P.box(.045, .004, .62, "canvas", 0, (s*.085, .053, .40)), b).join(P.box(.055, .010, .035, STEEL, 0, (s*.085, .058, .46)), b)
        m.join(P.cyl(.026, .06, STEEL, 10).turned("y", 90).at(s*.157-.03, 0, .21))
    return seat_joints(m.join(P.cyl(.034, .018, STEEL, 8).at(0, .085, .525)))


def seat_joints(m):
    """What holds a seat's back, side pads and slide bar to its pan. Also right for F.seat()."""
    b = chain(T(0, -.235, .54), rot("x", 10))
    m.join(P.box(.44, .05, .62, "darkmetal", 0, (0, -.035, .37)), b)
    for s in (-1, 1):
        m.join(P.box(.018, .17, .20, "darkmetal", 0, (s*.258, -.26, .48))).join(P.box(.09, .40, .05, "darkmetal", 0, (s*.20, .03, .435)))
        m.join(P.rod((s*.10, .15, .385), (s*.10, .285, .368), .008, STEEL, 6))
    return m


# ------------------------------------------------------------------ what hangs on the walls of a lived-in room
def radiator(w=.9, h=.5):
    """Ribbed cabin heater on z = 0 facing +Z, with its feed pipes going down into the floor `h`/2+.12 below."""
    m = P.box(w, h, .03, CAST, 0, (0, 0, .045))
    n = round(w/.10)
    for i in range(n):
        m.join(P.box(.068, h-.05, .05, CREAM, .014, ((i-(n-1)/2)*w/n, 0, .075)))
    for y in (-h/2+.03, h/2-.03):
        m.join(P.rod((-w/2, y, .07), (w/2, y, .07), .024, CREAM, 12))
    for s in (-1, 1):
        m.join(P.box(.05, .06, .03, CAST, 0, (s*w*.3, h/2-.08, .015))).join(P.box(.05, .06, .03, CAST, 0, (s*w*.3, -h/2+.08, .015)))
        m.join(P.tube([(s*w/2, -h/2+.03, .07), (s*(w/2+.06), -h/2+.03, .07), (s*(w/2+.06), -h/2-.12, .07)], .012, COPPER, 10, .03))
    return m.join(P.lathe([(.022, 0), (.024, .03), (.018, .045), (0, .045)], DARK, 12).turned("y", 90).at(w/2+.004, h/2-.03, .07))


def coat(mat=OLIVE, h=.92, seed=1):
    """Work jacket on a hook. The hook's plate is on z = 0 at the origin, the jacket hangs down from it."""
    rng = np.random.default_rng(seed)
    a = rng.uniform(0, 6, 3)
    m = P.box(.05, .08, .008, STEEL, 0, (0, 0, .004)).join(P.tube([(0, .01, .006), (0, .01, .06), (0, .045, .075)], .006, STEEL, 8, .02))
    n, rows = (13, 5) if fine() else (6, 3)
    g = []
    for i in range(n+1):
        u, col = 2*i/n-1, []
        for j in range(rows):
            t = j/(rows-1)
            wide = .05+.20*min(1, t*4.5)**.6+.03*t
            fold = .5+.5*math.cos(u*9+a[0]+t*.8)*min(1, t*2)
            col.append((u*wide, .02-h*t-.05*(abs(u) > .8)*t, .022+(.075+.05*t)*(1-u*u)**.5*(.72+.28*fold)))
        g.append(col[::-1])
    m.join(cloth(g, mat, .008, back=True))
    if fine():
        for s in (-1, 1):                                        # sleeves
            p = [(s*.10, -.085, .050), (s*.215, -.24, .075), (s*.240, -.46, .080), (s*.235, -.68, .085)]
            m.join(P.tube(p, .046, mat, 9 if LIGHT[0] else 12, 0 if LIGHT[0] else .06)).join(P.rod((s*.236, -.655, .083), (s*.2345, -.695, .0855), .050, DARK, 9 if LIGHT[0] else 12))
            m.join(P.lathe([(.046, -.004), (.036, .022), (0, .034)], mat, 9 if LIGHT[0] else 12).turned("x", -90).turned("z", 36.6*s).at(*p[0]))
        m.join(P.rod((-.05, -.005, .055), (.05, -.005, .055), .028, mat, 9 if LIGHT[0] else 12))
        for k in range(4):
            t = (.19+.16*k)/h
            m.join(P.cyl(.011, .010, STEEL, 6).at(0, .02-h*t, .024+(.075+.05*t)*(.72+.28*(.5+.5*math.cos(a[0]+t*.8)*min(1, t*2)))))
    return m


def medicine():
    """First-aid cabinet on z = 0 facing +Z: white box, green cross, hinged door with a catch."""
    m = P.box(.36, .42, .13, pal("#8C9C97", .7), .012, (0, 0, .065)).join(P.box(.33, .39, .012, WHITE, .004, (0, 0, .137)))
    for w, h in ((.17, .055), (.055, .17)):
        m.join(P.box(w, h, .004, pal("#2E7A4C", .6), 0, (0, .03, .145+.0005*(w > h))))
    for y in (-.12, .12):
        m.join(P.rod((-.172, y-.025, .135), (-.172, y+.025, .135), .008, STEEL, 8))
    return m.join(P.box(.045, .03, .016, STEEL, .003, (.14, -.03, .150)))


def wall_cupboard(w=.9, h=.55, d=.28, mat=OLIVE):
    """Two-door cupboard hung on a wall, on z = 0 facing +Z."""
    m = P.box(w, h, d, mat, .010, (0, 0, d/2))
    for s in (-1, 1):
        m.join(P.box(w/2-.02, h-.03, .014, mat, .004, (s*w/4, 0, d+.007)))
        m.join(P.tube([(s*.05, -.08, d+.012), (s*.05, -.08, d+.040), (s*.05, .04, d+.040), (s*.05, .04, d+.012)], .006, STEEL, 8, .012))
        for y in (-h*.32, h*.32):
            m.join(P.rod((s*(w/2-.006), y-.025, d+.006), (s*(w/2-.006), y+.025, d+.006), .008, STEEL, 8))
    return m


def skirting(ln, high=.16, rub=.95):
    """Kick plate along the foot of a wall and a rubbing strip at hip height, on z = 0 facing +Z, from x = 0 to ln, y up from the floor."""
    m = P.box(ln, high, .014, CAST, 0, (ln/2, high/2, .007))
    m.join(P.box(ln, .09, .026, "wood", 0, (ln/2, rub, .009))) if rub else None
    n = max(2, round(ln/(2.4 if LIGHT[0] else .7))+1)
    p = [.06+(ln-.12)*i/(n-1) for i in range(n)]
    if fine():
        m.join(bolts([(x, high*.72, .014) for x in p]+[(x, rub, .022) for x in p if rub], .009, .005, STEEL))
    return m


# ------------------------------------------------------------------ for the big ships: more kinds of thing, few triangles each
def crate(color="#5D6146", s=1.2, h=1.15):
    """Cargo crate on z = 0: pressed panels in an angle-iron frame, on skids, with latches and lifting eyes."""
    c, e = pal(color, .7), .07
    m = P.box(s-.05, s-.05, h-.12, c, 0, (0, 0, h/2+.03))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(e, e, h-.08, "darkmetal", 0, (a*(s-e)/2, b*(s-e)/2, h/2+.04)))
        for z in (.115, h-e/2):
            m.join(P.box(s-2*e, e, e, "darkmetal", 0, (0, a*(s-e)/2, z))).join(P.box(e, s-2*e, e, "darkmetal", 0, (a*(s-e)/2, 0, z)))
        m.join(P.box(.12, s-.06, .08, BLACK, 0, (a*s*.33, 0, .04)))
    if fine():
        for k in range(0, 4, 2 if LIGHT[0] else 1):
            g = P.box(s-.34, .05, .012, c, 0, (0, .10, .004)).join(P.box(s-.34, .05, .012, c, 0, (0, -.18, .004)))
            for x in (-.28, .28):
                g.join(P.box(.07, .13, .025, STEEL, .004, (x, h/2-.13, .012)))
            m.join(front(g).turned("z", 90*k).moved(rot("z", 90*k) @ T(0, -(s-.05)/2, 0) @ rot("z", -90*k)).at(0, 0, h/2+.03))
        for a in () if LIGHT[0] else (-1, 1):
            m.join(P.tube([(a*.42, -.05, h-.02), (a*.42, -.05, h+.035), (a*.42, .05, h+.035), (a*.42, .05, h-.02)], .010, STEEL, 6, .02))
    return m


def bench(ln=2.6, w=.42, h=.48, mat="wood"):
    """Slatted bench along X on bolted hoops. Stands on the origin."""
    m, n = Mesh(), max(2, round(ln/1.1)+1)
    for k in (-1, 0, 1):
        m.join(P.box(ln, w*.30, .035, mat, .006, (0, k*w*.333, h-.018)))
    for i in range(n):
        x, y = -ln/2+.2+(ln-.4)*i/(n-1), w*.40
        m.join(P.tube([(x, -y, 0), (x, -y, h-.055), (x, y, h-.055), (x, y, 0)], .018, YELLOW, 6 if LIGHT[0] else 10, .03 if LIGHT[0] else .05))
        for s in (-1, 1) if fine() else ():
            m.join(P.box(.10, .07, .010, CAST, 0, (x, s*y, .005))).join(bolts([] if LIGHT[0] else [(x+a*.035, s*y, .010) for a in (-1, 1)], .008, .006))
    return m


def table(w=2.4, d=.95, h=.76, mat="wood"):
    """Mess table along X: top with a steel edge, two turned pedestals bolted down, a foot rail between."""
    m = P.box(w, d, .035, mat, .008, (0, 0, h-.018)).join(P.box(w+.02, d+.02, .022, STEEL, .004, (0, 0, h-.046)))
    for s in (-1, 1):
        x = s*(w/2-.42)
        m.join(P.lathe([(.20, 0), (.20, .02), (.06, .06), (.045, .10), (.045, h-.16), (.10, h-.08), (.10, h-.056), (0, h-.056)], CAST, 14).at(x, 0, 0))
        m.join(bolts([(x+.16*c, .16*q, .027) for c, q in ((1, 0), (-1, 0), (0, 1), (0, -1))], .012, .010)) if fine() else None
    return m.join(P.box(w-.84, .05, .05, CAST, 0, (0, 0, .24)))


def sofa(w=1.8, mat="leather"):
    """Padded settee on a steel base, back at y = 0, facing -Y."""
    n = max(1, round(w/.7))
    m = P.box(w, .62, .26, OLIVE, .008, (0, -.33, .20)).join(P.box(w-.06, .54, .07, BLACK, 0, (0, -.32, .035))).join(P.box(w, .05, .62, OLIVE, .006, (0, -.027, .56)))
    for k in range(n):
        x = (k-(n-1)/2)*(w-.02)/n
        m.join(pad((w-.03)/n, .58, .13, mat, .045, mid=1).at(x, -.35, .39)).join(pad((w-.03)/n, .12, .42, mat, .045, mid=1).turned("x", 7).at(x, -.10, .68))
    for s in (-1, 1):
        m.join(P.box(.07, .60, .24, "wood", .015, (s*(w/2+.03), -.31, .49)))
    return m


def helmet(shell=CREAM, visor=pal("#6B4A1C", .12, .7)):
    """Pressure helmet standing on its neck ring at the origin, visor towards -Y."""
    m = P.lathe([(.125, 0), (.145, .005), (.145, .035), (.128, .045), (.150, .10), (.160, .17), (.150, .24), (.115, .30), (.06, .33), (0, .338)], [STEEL, STEEL, STEEL, shell, shell, shell, shell, shell, shell], 14)
    g = [[(.1665*math.cos(b)*math.sin(a), -.1665*math.cos(b)*math.cos(a), .175+.1665*math.sin(b)) for b in np.radians(np.linspace(-21, 34, 4))] for a in np.radians(np.linspace(-62, 62, 7))]
    m.join(cloth(g, visor, .010))
    if fine():
        e = [(.170*math.cos(b)*math.sin(a), -.170*math.cos(b)*math.cos(a), .175+.170*math.sin(b)) for a, b in np.radians([(-62, -21), (-30, -21), (0, -21), (30, -21), (62, -21), (64, 6), (62, 34), (30, 34), (0, 34), (-30, 34), (-62, 34), (-64, 6), (-62, -21)])]
        m.join(P.tube(e, .008, YELLOW, 4 if LIGHT[0] else 6))
        for s in (-1, 1):
            m.join(P.rod((s*.150, 0, .17), (s*.178, 0, .17), .034, CAST, 10))
    return m


def suit(mat=YELLOW, seed=1):
    """Pressure suit hung on a wall at y = 0, facing -Y: helmet, stiff collar, bellows at the joints, gloves and boots.
    Boots 0.06 m above the origin, on a rack that holds it at the shoulders."""
    m = P.box(.50, .03, .10, CAST, .004, (0, -.015, 1.42)).join(P.box(.34, .12, .04, CAST, .004, (0, -.08, 1.42)))
    y = -.21
    m.join(P.lathe([(.10, .84), (.19, .88), (.20, 1.02), (.205, 1.22), (.19, 1.38), (.145, 1.46), (.14, 1.49)], [mat, DARK, mat, mat, mat, STEEL], 16).moved(np.diag([1.12, .72, 1, 1])).at(0, y, 0))
    m.join(helmet().at(0, y, 1.47))
    for s in (-1, 1):
        m.join(P.tube([(s*.15, y, 1.36), (s*.27, y-.01, 1.24), (s*.30, y-.03, 1.02), (s*.29, y-.07, .82)], .066, mat, 9 if LIGHT[0] else 12, 0 if LIGHT[0] else .08))
        m.join(P.tube([(s*.10, y, .92), (s*.115, y-.01, .55), (s*.115, y-.005, .24)], .088, mat, 9 if LIGHT[0] else 12, 0 if LIGHT[0] else .05))
        if fine():
            for p, r in (((s*.300, y-.025, 1.04), .074), ((s*.115, y-.008, .54), .096)):
                for k in (-1, 0, 1):
                    m.join(P.lathe([(r-.012, -.014), (r, 0), (r-.012, .014)], DARK, 9 if LIGHT[0] else 12).at(p[0], p[1], p[2]+.030*k))
            m.join(P.rod((s*.290, y-.070, .82), (s*.289, y-.075, .785), .072, STEEL, 12))
        m.join(P.box(.085, .075, .15, BLACK, .025, (s*.288, y-.085, .715))).join(P.box(.035, .04, .09, BLACK, .012, (s*.245, y-.10, .73)))
        m.join(P.lathe([(.094, .10), (.098, .11), (.098, .26), (.092, .27)], BLACK, 12).at(s*.115, y-.005, 0)).join(P.box(.135, .29, .10, BLACK, .030, (s*.115, y-.05, .115))).join(P.box(.142, .30, .025, "rubber", .004, (s*.115, y-.05, .072)))
    m.join(P.box(.24, .10, .20, CAST, .012, (0, y-.165, 1.17)))
    if fine():
        m.join(on_front(switches(3, 1, .05, seed), 0, y-.215, 1.20)).join(bolts([(0, 0, 0)], .01, .01).at(0, y-.2, 1.27))
        m.join(cable([(-.09, y-.17, 1.08), (-.13, y-.24, .98), (-.24, y-.12, .95), (-.20, y+.06, 1.05)], .014, HOSE, 8)).join(cable([(.09, y-.17, 1.08), (.13, y-.24, .98), (.24, y-.12, .95), (.20, y+.06, 1.05)], .014, PIPERED, 8))
    return m


def on_front(m, x, y, z):
    """A thing drawn on z = 0 facing +Z, put on an upright face that looks towards -Y."""
    return front(m).at(x, y, z)


def helmets(n=3, w=.42, d=.36):
    """Bracketed shelf of helmets, for on_wall: against z = 0, shelf at y = 0."""
    m = tray(n*w+.06, d, YELLOW, .04)
    for k in range(n):
        m.join(helmet(CREAM if k % 3 else YELLOW).turned("z", (-14, 6, 20)[k % 3]).at((k-(n-1)/2)*w, -d/2, 0))
    return m


def sick_bed(length=2.0, w=.85, seed=1):
    """Hospital bed along Y, head towards +Y: a lifting pedestal, raised back rest, blanket, side rails, drip stand."""
    m = P.box(.60, 1.1, .05, CAST, .008, (0, 0, .025)).join(P.box(.30, .46, .34, WHITE, .015, (0, 0, .22))).join(P.box(.24, .40, .10, STEEL, .004, (0, 0, .43)))
    m.join(P.box(w, length, .05, WHITE, .015, (0, 0, .50)))
    a = T(0, length*.14, .53) @ rot("x", 24)
    m.join(pad(w-.06, length*.62, .11, "cloth", .04, mid=1).at(0, -length*.175, .58)).join(pad(w-.06, length*.36, .11, "cloth", .04, mid=1).at(0, length*.19, .055), a)
    m.join(P.box(w-.10, length*.36, .02, STEEL, 0, (0, length*.19, -.01)), a)
    m.join(pad(.56, .34, .11, WHITE, .05, crown=.02, k=2, mid=3).at(0, length*.25, .155), a)
    m.join(P.rod((0, length*.40, .52), (0, length*.44, .80), .016, STEEL, 8))
    if fine():
        rng = np.random.default_rng(seed)
        ph, e, r = rng.uniform(0, 6, 4), w/2-.02, .05
        def over(u, y):                                          # u from side to side, down over both edges
            flat = e-r
            s, q = math.copysign(1, u), abs(u)
            t = min(max(0, q-flat)/r, math.pi/2)
            d = max(0, q-flat-r*math.pi/2)
            z = .012*math.sin(5*y+ph[0]+3*u)*(q < flat)
            return (s*(min(q, flat)+(r+.012)*math.sin(t)), y, .635-r+(r+.012)*math.cos(t)-d+z)
        us = np.r_[np.linspace(-e-.13, -e+r, 5)[:-1], np.linspace(-e+r, e-r, 7), np.linspace(e-r, e+.13, 5)[1:]]
        m.join(cloth([[over(u, y) for y in np.linspace(-length/2+.05, length*.10, 8)] for u in us], pal("#6E8C86", .95), .010))
        for s in (-1, 1):
            m.join(P.tube([(s*(w/2+.007), -.30, .50), (s*(w/2+.007), -.30, .80), (s*(w/2+.007), .22, .80), (s*(w/2+.007), .22, .50)], .012, STEEL, 8, .05))
        for y in (-length/2, length/2):
            m.join(P.tube([(-w/2+.05, y, .50), (-w/2+.05, y, .86), (w/2-.05, y, .86), (w/2-.05, y, .50)], .016, STEEL, 8, .06)).join(P.box(w-.13, .02, .22, WHITE, .006, (0, y, .70)))
    return m


def drip():
    """Drip stand on a five-star foot, with a bag and its line."""
    m = P.rod((0, 0, .06), (0, 0, 1.95), .012, STEEL, 8)
    for k in range(5):
        c, s = math.cos(1.257*k), math.sin(1.257*k)
        m.join(P.rod((0, 0, .09), (.24*c, .24*s, .05), .012, STEEL, 6)).join(P.rod((.24*c-.02*s, .24*s+.02*c, .024), (.24*c+.02*s, .24*s-.02*c, .024), .024, BLACK, 10))
    m.join(P.tube([(-.13, 0, 1.90), (-.13, 0, 1.95), (.13, 0, 1.95), (.13, 0, 1.90)], .006, STEEL, 6, .02))
    m.join(pad(.11, .035, .20, pal("#D9DCCB", .3), .015, mid=1).at(-.13, 0, 1.78)).join(P.box(.04, .015, .03, STEEL, 0, (-.13, 0, 1.89)))
    return m.join(cable([(-.13, 0, 1.68), (-.13, -.02, 1.50), (-.06, -.03, 1.20), (.0, -.02, 1.02)], .004, WHITE, 5))


def monitor(w=.46, h=.32):
    """Bedside monitor on a wall arm, on z = 0 facing +Z: pulse and breath traces, four keys, two leads."""
    m = P.box(.10, .16, .02, CAST, .004, (0, 0, .01)).join(P.rod((0, 0, .02), (0, 0, .12), .020, STEEL, 10))
    m.join(P.box(w, h, .07, WHITE, .015, (0, 0, .15))).join(P.box(w-.10, h-.08, .004, pal("#10201C", .2), 0, (-.03, .01, .187)))
    x0, wide = -w/2+.05, w-.14
    for y, mat, f in ((.06, "lightgreen", lambda t: .045*math.exp(-((t*3 % 1-.5)/.05)**2)-.02*math.exp(-((t*3 % 1-.6)/.05)**2)), (-.05, "lightamber", lambda t: .018*math.sin(18*t))):
        q = [(x0+wide*i/36, y+f(i/36)) for i in range(37)]
        m.add([(a, b+d, .190) for a, b in q for d in (-.002, .002)], [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(36)], mat)
    for k in range(4):
        m.join(P.box(.030, .022, .008, (RED, CREAM, CREAM, YELLOW)[k], .002, (w/2-.035, .09-.05*k, .188)))
    m.join(P.box(.05, .07, .02, CAST, 0, (-.10, -h/2-.06, .01))).join(P.rod((-.10, -h/2-.05, .02), (-.10, -h/2-.04, .05), .006, STEEL, 6))
    return m.join(cable([(.08, -h/2, .15), (.09, -h/2-.14, .11), (0, -h/2-.24, .06), (-.09, -h/2-.14, .04), (-.10, -h/2-.045, .035)], .005, BLACK, 5))


def rack(k=0, w=.98, d=.66, h=2.1):
    """Instrument rack on z = 0, back at y = 0, facing -Y: an open frame of drawers, each a different set of gear."""
    m = P.box(w-.10, d-.06, h-.12, "harrow_grey", 0, (0, -d/2+.02, h/2+.03)).join(P.box(w, d, .06, CAST, 0, (0, -d/2, .03)))
    for x in (-w/2+.025, w/2-.025):
        m.join(P.box(.05, .06, h-.06, YELLOW, .006, (x, -d+.03, h/2+.03))).join(P.box(.04, .06, h-.06, YELLOW, 0, (x, -.03, h/2+.03)))
        m.join(P.box(.04, d-.12, .05, YELLOW, 0, (x, -d/2, h-.025)))
    m.join(P.box(w-.10, .05, .05, YELLOW, 0, (0, -d+.03, h-.025)))
    if not fine():
        return m
    rng, f = np.random.default_rng(k), -d+.052
    z = .14
    for i, what in enumerate(rng.permutation(5)):
        g, high = P.box(w-.12, .345, .014, (CAST, DARK)[(i+k) % 2], 0, (0, 0, .007)), .37
        if what == 0:
            g.join(gauges(2, .085, tuple(int(a) for a in rng.integers(30, 220, 2))).at(-.12, 0, .014)).join(bulb_row(4, k).at(.32, 0, .014))
        elif what == 1:
            g.join(switches(6, 2, .10, k+3).at(0, 0, .014))
        elif what == 2:
            g.join(louvre(w-.30, .24, DARK, .045).at(0, 0, .014))
        elif what == 3:                                          # a round trace tube with its knobs
            g.join(P.lathe([(.115, 0), (.120, .035), (.100, .040), (.098, .022)], CAST, 14).at(-.22, 0, .014)).join(P.cyl(.099, .008, pal("#12261E", .2), 14).at(-.22, 0, .026))
            q = [(-.31+.18*j/24, .045*math.sin(j*.9+k)*math.exp(-((j-12)/8)**2)) for j in range(25)]
            g.add([(a, b+e, .0365) for a, b in q for e in (-.0018, .0018)], [(2*j, 2*j+2, 2*j+3, 2*j+1) for j in range(24)], "lightgreen")
            for a in range(3):
                for b in (-.07, .07):
                    g.join(P.lathe([(.024, 0), (.019, .022), (0, .022)], BLACK, 8).at(.02+.14*a, b, .014)).join(P.box(.004, .020, .004, CREAM, 0, (.02+.14*a, b+.006, .037)))
        else:                                                    # plug board
            for a in range(8):
                for b in range(3):
                    g.join(quads([(-.344+.094*a, -.104+.09*b, -.316+.094*a, -.076+.09*b)], .0155, BRASS)).join(quads([(-.337+.094*a, -.097+.09*b, -.323+.094*a, -.083+.09*b)], .0165, BLACK))
            for a, b, c in ((0, 3, HOSE), (3, 7, PIPERED)):
                x0, x1 = -.33+.094*a, -.33+.094*b
                g.join(cable([(x0, .09, .02), (x0, .08, .07), ((x0+x1)/2, -.06, .10), (x1, -.08, .07), (x1, -.09, .02)], .007, c, 4, 2))
        for s in (-1, 1):
            g.join(P.box(.012, .13, .010, STEEL, 0, (s*(w/2-.085), 0, .040)))
            for q in (-.055, .055):
                g.join(P.box(.010, .012, .026, STEEL, 0, (s*(w/2-.085), q, .025)))
        m.join(on_front(g, 0, f, z+high/2))
        z += high+.012
    return m


def bulb_row(n=4, seed=0):
    """Column of small lamps on z = 0."""
    m, e = Mesh(), 4 if LIGHT[0] else 6
    for k in range(n):
        m.join(P.lathe([(.014, 0), (.013, .006), (.008, .006)], STEEL, e).at(0, (k-(n-1)/2)*.06, 0)).join(P.lathe([(.009, .005), (.006, .015), (0, .015)], ("lightgreen", "lightamber", "lightgreen", "lightred")[(k+seed) % 4], e).at(0, (k-(n-1)/2)*.06, 0))
    return m


def fridge(w=.7, d=.62, h=1.9, mat=CREAM):
    """Cold store: two insulated doors with lever handles, a grille below and a dial. Back at y = 0, facing -Y."""
    m = P.box(w, d-.05, h-.10, mat, .012, (0, -(d-.05)/2, h/2+.05)).join(P.box(w-.06, d-.10, .10, SOOT, 0, (0, -d/2+.03, .05)))
    for z, a in ((.10+.36, .66), (1.36, 1.06)):
        m.join(P.box(w-.02, .05, a, mat, .018, (0, -d+.025, z)))
        m.join(P.rod((-w/2+.10, -d-.045, z+.10), (-w/2+.10, -d-.045, z-.14), .012, STEEL, 8))
        for q in (.08, -.12):
            m.join(P.rod((-w/2+.10, -d, z+q), (-w/2+.10, -d-.045, z+q), .010, STEEL, 8))
        for q in (-a*.36, a*.36):
            m.join(P.box(.05, .025, .07, STEEL, .004, (w/2-.02, -d-.005, z+q)))
    return m.join(on_front(gauges(1, .045), .10, -d, 1.70))


def galley(w=3.06, d=.97):
    """Ship's kitchen along X with its back at y = 0, facing -Y: cupboards, worktop, sink, stove, and a shelf above."""
    g = P.box(w-.10, .88, .84, CAST, .008, (0, -.44, .48)).join(P.box(w-.16, .80, .08, SOOT, 0, (0, -.42, .04)))
    x = -w*.23
    g.join(cupboards(w-.12, .80, max(4, round(w*2)), drawers=(1,)).at(0, -.88, .09)).join(worktop(w, d, (x, -.47, .40, .34)).at(0, 0, .938))
    g.join(basin(.44, .38).at(x, -.47, .938)).join(tap().at(x, -.20, .938)).join(hob().at(.85, -.46, .938)).join(kettle().turned("z", 215).at(.725, -.425, .958)).join(pan().turned("z", -70).at(.975, -.425, .958))
    g.join(P.box(.42, .30, .03, "wood", .008, (.12, -.50, .953)))
    for k in range(3):
        g.join(dish().at(x-.48, -.45, .938+.014*k))
    shelf = tray(2.9, .30, YELLOW, .05)
    for k, c in enumerate(("#7A3B2A", "#35506A", "#CFC6AE", "#5D6146", "#B0652F", "#CFC6AE")):
        shelf.join(jar(.07, .19+.03*(k % 3), pal(c, .6)).at(-1.25+.21*k, -.14, 0))
    for k in range(5):                                           # mugs on hooks under the shelf
        shelf.join(P.tube([(.35+.17*k, -.2, -.01), (.35+.17*k, -.2, -.035), (.35+.17*k, -.23, -.035), (.35+.17*k, -.23, -.022)], .003, STEEL, 6)).join(
            mug((RED, CREAM, PIPEBLUE)[k % 3]).turned("y", -90).at(.398+.17*k, -.215, -.099))
    shelf.join(dish(.13).at(.45, -.15, 0)).join(dish(.13).at(.45, -.15, .014)).join(pan(.10, PIPERED).at(.85, -.15, 0)).join(books(4, 5).at(1.15, -.215, 0))
    return g.join(shelf.at(0, 0, 1.55))


def drill_press(mat=PIPEBLUE):
    """Pillar drill on the origin, facing -Y, 1.65 m tall."""
    m = P.box(.42, .56, .06, CAST, .010, (0, -.02, .03)).join(P.rod((0, .12, .06), (0, .12, 1.60), .042, STEEL, 14))
    m.join(P.box(.36, .36, .035, CAST, .006, (0, -.10, .86))).join(P.box(.10, .16, .10, CAST, .010, (0, .08, .83)))
    m.join(P.box(.20, .46, .22, mat, .025, (0, -.04, 1.42))).join(P.box(.24, .50, .07, mat, .020, (0, 0, 1.57)))
    m.join(P.rod((0, .24, 1.28), (0, .24, 1.52), .085, CAST, 14))
    m.join(P.lathe([(0, 0), (.035, 0), (.042, .10), (.042, .18)], STEEL, 12).at(0, -.17, 1.14)).join(P.rod((0, -.17, 1.14), (0, -.17, 1.02), .007, STEEL, 6))
    m.join(P.rod((.10, -.10, 1.38), (.15, -.10, 1.38), .035, STEEL, 12))
    for k in range(3):
        c, s = math.cos(2.09*k+.5), math.sin(2.09*k+.5)
        m.join(P.rod((.14, -.10, 1.38), (.16, -.10+.17*c, 1.38+.17*s), .008, STEEL, 6)).join(P.rod((.158, -.10+.15*c, 1.38+.15*s), (.163, -.10+.20*c, 1.38+.20*s), .016, BLACK, 8))
    m.join(on_front(P.box(.07, .10, .02, DARK, .004, (0, .0, .01)).join(P.cyl(.014, .012, RED, 8).at(0, -.02, .02)).join(P.cyl(.014, .012, pal("#3C7A4A"), 8).at(0, .02, .02)), 0, -.27, 1.43))
    m.join(vice().moved(np.diag([.55, .55, .55, 1])).at(0, -.10, .878))
    return m


def charts(n=5, seed=2):
    """Rolled charts lying in a rack along Y, on z = 0, 0.8 m long."""
    rng, m = np.random.default_rng(seed), Mesh()
    for k in range(n):
        r, y = rng.uniform(.026, .038), rng.uniform(-.05, .05)
        m.join(P.lathe([(r*.75, -.38), (r, -.38), (r, .38), (r*.75, .38), (r*.72, -.36)], CREAM, 12).turned("x", 90).at(.085*(k-(n-1)/2), y, r))
        m.join(P.lathe([(r+.0005, -.012), (r+.002, 0), (r+.0005, .012)], RED if k % 2 else HOSE, 12).turned("x", 90).at(.085*(k-(n-1)/2), y, r))
    return m


def paper(name, sheet, x=0, y=0, z=0, **how):
    """A printed sheet of art/print set `name` on a board at z, facing +Z, its middle at (x, y)."""
    from shipkit.print import printed
    return printed(name, sheet, **how).turned("x", -90).at(x, y, z)


def pinned(w, h, name, sheets, mat=CAST, **how):
    """board() with printed sheets on it. sheets: (sheet, x, y, lean in degrees)."""
    from shipkit.print import printed
    m = board(w, h, mat)
    for k, (s, x, y, lean) in enumerate(sheets if fine() else ()):
        m.join(printed(name, s, **{"hold": "tape", "lean": 1 if k % 2 else -1, "curl": .008, **how}).turned("x", -90).turned("z", lean).at(x, y, .0082))
    return m


def clock(r=.15, at=(10, 9)):
    """Ship's clock on z = 0 facing +Z: brass ring, white dial, twelve marks and two hands."""
    m = P.lathe([(r, 0), (r+.006, .012), (r+.004, .040), (r-.012, .046), (r-.016, .030)], BRASS, 24).join(P.cyl(r-.012, .030, CREAM, 24))
    for k in range(12):
        m.join(P.box(.006 if k % 3 else .010, r*(.12 if k % 3 else .20), .002, INK, 0, (0, r*.76, .031)).turned("z", -30*k))
    for a, ln, w in ((30*at[0]+at[1]/2, r*.48, .012), (6*at[1], r*.72, .007)):
        m.join(P.box(w, ln, .003, INK, 0, (0, ln*.42, .034 if w > .01 else .038)).turned("z", -a))
    return m.join(P.cyl(.011, .012, INK, 8).at(0, 0, .030))


def dartboard(r=.225):
    """Dartboard in an old tyre on z = 0 facing +Z, three darts in it."""
    m = P.lathe([(r, 0), (r+.05, 0), (r+.065, .02), (r+.06, .05), (r+.01, .052), (r, .035)], BLACK, 28).join(P.cyl(r+.002, .034, pal("#2A2622", .9), 28))
    a = lambda k: math.radians(18*k-9)
    for r0, r1, two in ((.10, .565, (CREAM, INK)), (.565, .625, (RED, OLIVE)), (.625, .94, (CREAM, INK)), (.94, 1, (RED, OLIVE))):
        for k in range(20):
            q = [(r*.80*q_*math.cos(t), r*.80*q_*math.sin(t), .0375) for q_, t in ((r0, a(k)), (r1, a(k)), (r1, a(k+1)), (r0, a(k+1)))]
            m.add(q, [(0, 1, 2, 3)], two[k % 2])
    m.join(P.cyl(r*.08, .004, OLIVE, 14).at(0, 0, .034)).join(P.cyl(r*.04, .0055, RED, 12).at(0, 0, .034))
    for x, y, c in ((.02, .05, RED), (-.06, .02, YELLOW), (.09, -.07, RED)):
        d = P.rod((0, 0, 0), (0, 0, .055), .0035, BRASS, 6).join(P.rod((0, 0, .055), (0, 0, .10), .002, DARK, 6))
        for t in (0, 90):
            d.join(P.box(.026, .0032, .034, c, 0, (0, 0, .094)).turned("z", t))
        m.join(d.turned("x", 9).at(x, y, .034))
    return m


def radio(w=.34, h=.20, d=.13):
    """Table radio standing on the origin, facing -Y: slatted speaker, tuning dial, two knobs, a carrying handle."""
    m = P.box(w, d, h, "wood", .012, (0, -d/2, h/2+.008)).join(P.box(w-.03, .006, h-.03, CREAM, .002, (0, -d-.001, h/2+.008)))
    for x in (-w*.38, w*.38):
        m.join(P.box(.03, .08, .010, BLACK, 0, (x, -d/2, .005)))
    for k in range(7):
        m.join(P.box(w*.44, .008, .007, OLIVE, 0, (-w*.20, -d-.006, .045+.019*k)))
    m.join(front(P.cyl(.042, .008, INK, 18).join(P.cyl(.036, .010, "lightamber", 18)).join(P.box(.003, .034, .003, RED, 0, (.004, .008, .0115)))).at(w*.27, -d-.003, h*.66))
    for x in (w*.17, w*.36):
        m.join(front(P.cyl(.016, .018, BLACK, 12)).at(x, -d-.003, h*.24))
    return m.join(P.tube([(-w*.32, -d/2, h+.004), (-w*.32, -d/2, h+.045), (w*.32, -d/2, h+.045), (w*.32, -d/2, h+.004)], .007, STEEL, 8, .025))

