"""Things for engine rooms and workshops: pipe fittings, cables, a bench, its vice, drawers, hand tools and a tool wall.

Metres, Z up. Wall fittings have their back on y = 0 and face -Y. Loose things stand on z = 0.
Hand tools hang the way they do on a peg: the peg at the origin, the tool below it, its back on y = 0.
"""
import math
import numpy as np
from .mesh import Mesh, fine, rot
from . import prims as P
from .mats import BLACK, DARK, GREY, RED, STEEL, WHITE, YELLOW, pal
from .soft import CHROME
from .things import INK, PAPER, shade

COPPER, BRASS = pal("#9A6241", .38, .85), pal("#A98B4C", .35, .9)
TOOL, ASH = pal("#A3A6A8", .28, .95), pal("#B08A56", .55)
CAST = pal("#2F5A5C", .5)


def _hex(r, h, mat=DARK):
    """Bolt head on z = 0."""
    return P.cyl(r, h, mat, 6, bevel=min(r, h)*.18 if r > .012 else 0)


def bolts(n, ring, r=.011, h=.012, mat=DARK, start=0.0):
    """n bolt heads in a circle on z = 0, each on a washer."""
    m = Mesh()
    for k in range(n):
        t = 2*math.pi*(k+start)/n
        q = _hex(r, h, mat)
        if fine() and r > .012:
            q.join(P.cyl(r*1.35, h*.22, STEEL, 10))
        m.join(q.turned("z", 17*k).at(ring*math.cos(t), ring*math.sin(t), 0))
    return m


# ---------------------------------------------------------------- pipes
def flange(r, mat=STEEL, n=6, thick=.016):
    """Bolted plate that closes a pipe of radius r onto a wall: plate on z = 0, neck and bolts up +Z."""
    R = r*1.35+.026
    m = P.lathe([(R, 0), (R, thick-.003), (R-.003, thick), (r+.010, thick), (r+.003, thick+.018), (r, thick+.020)], mat, 20, True)
    return m.join(bolts(n, (R+r+.010)/2, min(.009, (R-r)*.24), .009).at(0, 0, thick))


def joint(r, mat=STEEL, n=6):
    """Two flanges bolted face to face, centred, for the middle of a pipe along Z."""
    R = r*1.3+.022
    m = P.lathe([(r, -.026), (r+.007, -.015), (R, -.015), (R, -.002), (R-.004, 0), (R, .002), (R, .015), (r+.007, .015), (r, .026)], mat, 20)
    if fine():
        for k in range(n):
            t = 2*math.pi*k/n
            q = P.cyl(.0080, .046, DARK, 6).at(0, 0, -.023)
            m.join(q.at((R+r)/2*math.cos(t), (R+r)/2*math.sin(t), 0))
    return m


def pipe(points, r, mat, n=14, corner=None, ends=(True, True), joints=(), fit=STEEL):
    """Pipe through points with a bolted flange where it meets a wall or machine at each end.
    ends: which ends get one. joints: how far along (0 to 1 of the whole run, on a straight) to put a bolted joint."""
    p = [np.asarray(q, float) for q in points]
    c = r*2.4 if corner is None else corner
    m = P.tube(p, r, mat, n, c)
    if ends[0]:
        m.join(flange(r, fit).moved(P.between(p[0], p[1])))
    if ends[1]:
        m.join(flange(r, fit).moved(P.between(p[-1], p[-2])))
    run = np.r_[0, np.cumsum([np.linalg.norm(b-a) for a, b in zip(p, p[1:])])]
    for t in joints:
        d = t*run[-1]
        i = min(int(np.searchsorted(run, d, "right"))-1, len(p)-2)
        way = (p[i+1]-p[i])/np.linalg.norm(p[i+1]-p[i])
        a = p[i]+way*(d-run[i])
        m.join(joint(r, fit).moved(P.between(a, a+way)))
    return m


def wheel(r=.07, mat=RED):
    """Dished hand wheel, face up +Z, hub on z = 0."""
    k = r*.16
    m = P.lathe([(r-k+k*math.cos(t), .022+k*.8*math.sin(t)) for t in np.linspace(-math.pi, math.pi, 7)], mat, 22)
    for i in range(5):
        t = 2*math.pi*i/5
        c, s = math.cos(t), math.sin(t)
        m.join(P.tube([(r*.16*c, r*.16*s, .008), (r*.5*c, r*.5*s, .010), ((r-k)*c, (r-k)*s, .022)], r*.075, mat, 5))
    m.join(P.lathe([(r*.24, 0), (r*.24, .014), (r*.19, .018), (0, .018)], mat, 16, True))
    return m.join(_hex(r*.13, .010, BRASS).at(0, 0, .018))


def valve(r, mat=STEEL, hand=RED, size=None):
    """Globe valve for a pipe of radius r along Z, centred, its hand wheel towards -Y."""
    b = P.lathe([(r*1.05, -r*2.3), (r*1.15, -r*1.7), (r*1.6, -r*.9), (r*1.75, 0), (r*1.6, r*.9), (r*1.15, r*1.7), (r*1.05, r*2.3)], mat, 18)
    for s in (-1, 1):
        b.join(joint(r, mat).at(0, 0, s*r*2.5))
    neck = P.lathe([(r*1.1, 0), (r*1.1, r*1.75), (r*1.45, r*1.8), (r*1.45, r*2.15), (r*.8, r*2.25), (r*.65, r*3.0), (r*.35, r*3.05), (r*.22, r*3.05), (r*.22, r*4.1)], mat, 18)
    neck.join(bolts(6, r*1.24, r*.15, r*.14).at(0, 0, r*2.15))
    neck.join(wheel(size or r*1.9, hand).at(0, 0, r*4.0))
    return b.join(neck.turned("x", 90))


def clip(r, drop, mat=STEEL):
    """Saddle clip that holds a pipe of radius r, centred on the origin along Y, to a ceiling `drop` above its middle."""
    w = .022
    m = P.lathe([(r+.0005, -w/2), (r+.004, -w/2), (r+.004, w/2), (r+.0005, w/2)], mat, 14).turned("x", 90)
    m.join(P.box(.012, w, drop-r-.002, mat, 0, (0, 0, (drop+r)/2)))
    m.join(P.box(.070, w+.006, .005, mat, 0, (0, 0, drop-.0025)))
    if fine():
        for s in (-1, 1):
            m.join(_hex(.0065, .006).turned("x", 180).at(s*.025, 0, drop-.005))
    return m


def cables(points, mats, r=.009, ties=5, corner=.07, seed=1):
    """A bundle of cables that runs together through points, strapped every so often."""
    p = [np.asarray(q, float) for q in points]
    g = np.random.default_rng(seed)
    n = len(mats)
    k = max(1, round(math.sqrt(n)))
    m = Mesh()
    unit = lambda q: q/np.linalg.norm(q)
    ways = [unit(y-x) for x, y in zip(p, p[1:])]
    dirs = [ways[0]]+[unit(x+y) for x, y in zip(ways, ways[1:])]+[ways[-1]]
    frames, a = [], np.cross(ways[0], (0, 0, 1) if abs(ways[0][2]) < .8 else (1, 0, 0))
    for d in dirs:                                                     # carried along the run, so the bundle keeps its shape
        a = unit(a-d*np.dot(a, d))
        frames.append((a, np.cross(d, a)))
    off = [((i % k)-(k-1)/2+(.5 if (i//k) % 2 else 0), (i//k)*.88-((n-1)//k)*.44) for i in range(n)]
    for (u, w), mat in zip(off, mats):
        sag = g.uniform(-.25, .25, 2)
        m.join(P.tube([q+(e*(u+sag[0]*(0 < i < len(p)-1))+h*(w+sag[1]*(0 < i < len(p)-1)))*2*r for i, (q, (e, h)) in enumerate(zip(p, frames))], r, mat, 6, corner))
    run = np.r_[0, np.cumsum([np.linalg.norm(y-x) for x, y in zip(p, p[1:])])]
    R = r*(1+k*1.02)
    if fine():
        for t in np.linspace(.08, .92, ties):
            i = min(int(np.searchsorted(run, t*run[-1], "right"))-1, len(p)-2)
            way = (p[i+1]-p[i])/np.linalg.norm(p[i+1]-p[i])
            if min(t*run[-1]-run[i], run[i+1]-t*run[-1]) < corner:
                continue
            q = p[i]+way*(t*run[-1]-run[i])
            m.join(P.lathe([(R, -.004), (R+.002, 0), (R, .004)], BLACK, 10).moved(P.between(q, q+way)))
    return m


def gland(r=.018, mat=BRASS):
    """Cable gland on z = 0: the nut a cable passes through into a box."""
    return P.lathe([(r*1.5, 0), (r*1.5, .010), (r*1.2, .012), (r*.8, .024)], mat, 6, False, True, smooth=False)


def hose(a, b, leave, arrive, r=.085, mat=None, rib=.046):
    """Ribbed flexible duct from a to b with a clamped collar at each end. leave and arrive: how it points away from a, and away from b, in metres."""
    mat = mat or pal("#2C2B2A", .75)
    a, b = np.asarray(a, float), np.asarray(b, float)
    p, q = a+np.asarray(leave, float), b+np.asarray(arrive, float)
    n = 60
    ts = np.linspace(0, 1, n)
    c = np.array([(1-t)**3*a+3*t*(1-t)**2*p+3*t*t*(1-t)*q+t**3*b for t in ts])
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    k = max(4, int(run[-1]/rib))
    m = Mesh()
    rows, up = [], None
    seg = 14 if fine() else 9
    steps = 2*k+1 if fine() else 8
    for j in range(steps):
        d = j/(steps-1)*run[-1]
        q = np.array([np.interp(d, run, c[:, i]) for i in range(3)])
        w = np.array([np.interp(min(run[-1], d+.01), run, c[:, i])-np.interp(max(0, d-.01), run, c[:, i]) for i in range(3)])
        w /= np.linalg.norm(w)
        up = np.cross(w, (.3, .9, .1)) if up is None else up-w*np.dot(up, w)
        up /= np.linalg.norm(up)
        e, R = np.cross(w, up), r*(1 if j % 2 else .90) if fine() else r
        rows += [tuple(q+R*(math.cos(t)*up+math.sin(t)*e)) for t in np.linspace(0, 2*math.pi, seg, endpoint=False)]
    m.add(rows, [(i*seg+q, i*seg+(q+1) % seg, (i+1)*seg+(q+1) % seg, (i+1)*seg+q) for i in range(steps-1) for q in range(seg)], mat, smooth=True)
    for x, y in ((c[0], c[2]), (c[-1], c[-3])):
        m.join(P.lathe([(r*.98, 0), (r*1.10, .002), (r*1.10, .030), (r*.95, .034)], STEEL, 22).moved(P.between(x, y)))
    return m


# ---------------------------------------------------------------- controls
def pull(l=.2, stand=.05, r=.008, mat=CHROME):
    """Rack handle along X on two round feet, back on y = 0."""
    m = P.tube([(-l/2, -.002, 0), (-l/2, -stand, 0), (l/2, -stand, 0), (l/2, -.002, 0)], r, mat, 10, .022)
    for s in (-1, 1):
        m.join(P.lathe([(r*2, 0), (r*2, .003), (r*1.3, .006)], mat, 14).turned("x", 90).at(s*l/2, 0, 0))
    return m


def lamp(mat="lightgreen", r=.008):
    """Panel lamp in a chrome bezel, back on y = 0."""
    return P.lathe([(r*1.45, 0), (r*1.45, .004), (r, .006)], CHROME, 10).join(P.lathe([(r, .004), (r*.75, .009), (0, .0105)], mat, 10)).turned("x", 90)


def switch(up=True):
    """Toggle switch in a round nut, back on y = 0."""
    m = P.lathe([(.010, 0), (.010, .005), (.006, .006)], STEEL, 6, smooth=False).turned("x", 90)
    return m.join(P.rod((0, -.004, 0), (0, -.022, .010 if up else -.010), .0032, CHROME, 8))


def knob(r=.014, turn=30, mat=BLACK):
    """Pointer knob on a dial, back on y = 0."""
    m = P.lathe([(r, 0), (r, .003), (r*.86, .005), (r*.80, .015), (r*.70, .017), (0, .017)], mat, 14, True).turned("x", 90)
    return m.join(P.box(.0022, .001, r*.7, WHITE, 0, (0, -.0175, r*.36)).turned("y", turn))


def meter_bar(w=.030, h=.11, level=.6, mat="lightgreen"):
    """Upright level meter with a lit column, back on y = 0."""
    m = P.box(w, .012, h, BLACK, 0, (0, -.006, 0))
    n = 10
    for k in range(n):
        lit = k/n < level
        x0, x1, z0, z1 = -w*.15, w*.35, -h*.44+h*.09*k, -h*.385+h*.09*k
        m.add([(x0, -.0126, z0), (x1, -.0126, z0), (x1, -.0126, z1), (x0, -.0126, z1)], [(0, 1, 2, 3)], (mat if k < 8 else "lightamber") if lit else pal("#1E2A24", .6))
    return m


# ---------------------------------------------------------------- the bench
def vice(jaw=.125, open_=.045):
    """Engineer's bench vice, bolted down, jaws across X and opening to -Y. Base on z = 0, its middle at the origin."""
    c, z = CAST, .150
    m = P.lathe([(.080, 0), (.080, .010), (.072, .014), (.060, .018), (.052, .030), (.058, .036)], c, 26, True)
    for k in range(3):                                                 # ears with bolts
        t = math.radians(90+120*k)
        m.join(P.box(.040, .036, .012, c, .003, (.088, 0, .006)).join(_hex(.0095, .010, STEEL).at(.090, 0, .012)).turned("z", math.degrees(t)))
    m.join(P.lathe([(.060, .036), (.064, .039), (.064, .052), (.058, .056)], shade(c, .8), 26, True, True))
    m.join(P.rod((.062, 0, .045), (.092, 0, .045), .005, STEEL, 8)).join(P.rod((.088, -.026, .045), (.088, .026, .045), .0035, STEEL, 6))      # swivel lock
    # fixed jaw: side outline swept across
    def cast(outline, w):
        return P.slab(outline, -w/2, w/2, c).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    m.join(cast([(-.030, .054), (.066, .054), (.072, .070), (.066, .098), (.040, .108), (.040, .150), (.030, .158), (.012, .158), (.012, .108), (-.030, .104)], .076))
    m.join(P.box(jaw, .036, .042, c, .007, (0, .024, z-.012)))
    m.join(P.box(jaw*.42, .056, .018, c, .004, (0, .066, .108))).join(P.box(jaw*.36, .050, .004, TOOL, .001, (0, .066, .118)))                  # little anvil
    y = -open_
    m.join(P.box(.050, .150+open_, .040, shade(c, .85), .006, (0, y-.030+open_/2, .078)))                                                     # slide
    m.join(cast([(y-.052, .056), (y-.004, .056), (y-.004, .158), (y-.026, .158), (y-.048, .120)], .076))
    m.join(P.box(jaw, .030, .042, c, .007, (0, y-.016, z-.012)))
    for s, q in ((1, .010), (-1, y+.004)):                              # steel jaw plates, cross cut
        m.join(P.box(jaw-.004, .010, .026, TOOL, .001, (0, q-(0 if s > 0 else .006), z+.002)))
        if fine():
            for x in (-.036, .036):
                m.join(P.cyl(.005, .002, DARK, 8).turned("x", 90*s).at(x, q-(.005 if s > 0 else .001), z+.002))
    m.join(P.lathe([(.024, 0), (.026, .004), (.026, .016), (.020, .022)], shade(c, .85), 20, True, True).turned("x", 90).at(0, y-.050, .078))
    m.join(P.rod((0, y-.060, .078), (0, y-.108, .078), .0115, CHROME, 14))                                                                  # screw
    m.join(P.lathe([(.017, 0), (.019, .003), (.019, .026), (.015, .030)], TOOL, 18, True, True).turned("x", 90).at(0, y-.092, .078))
    h, e = y-.107, .092
    a = np.array([math.sin(math.radians(24)), 0, -math.cos(math.radians(24))])
    lo, hi = np.array([0, h, .078])+a*(e+.030), np.array([0, h, .078])-a*(e-.030)
    m.join(P.rod(lo, hi, .0058, CHROME, 10))
    for q, w in ((lo, a), (hi, -a)):
        m.join(P.lathe([(.0058, -.012), (.0100, -.008), (.0110, 0), (.0085, .007), (0, .009)], TOOL, 12).moved(P.between(q, q+w)))
    return m


def drawer(w, h, deep, card=None, mat=None, fill=None):
    """A drawer that can be pulled out: front on y = 0 with a label in a brass frame and a cupped steel handle, open box behind it.
    Centred on X and Z. card: sign(width, height) that returns the printed label, back on y = 0, facing -Y.
    fill(m, w, deep) may put things in the box, whose floor is z = 0 there."""
    mat, box = mat or pal("#4F6468", .5), pal("#8E918F", .45, .6)
    m = P.box(w, .020, h, mat, .004, (0, -.010, 0))
    iw, d, bh = w-.044, deep-.03, h-.040
    z0 = -h/2+.012
    m.join(P.box(iw, d, .004, box, 0, (0, d/2, z0)))
    for s in (-1, 1):
        m.join(P.box(.004, d, bh, box, 0, (s*(iw/2-.002), d/2, z0+bh/2)))
        m.join(P.box(.010, d*.96, .026, STEEL, 0, (s*(iw/2+.006), d/2, z0+bh*.45)))                                        # runner
    m.join(P.box(iw, .004, bh, box, 0, (0, d-.002, z0+bh/2)))
    # handle: a pressed steel pull, screwed on, with room for fingers behind it
    g = min(.15, w*.36)
    zz = -h*.10
    prof = [(-.0005, .012), (-.024, .010), (-.032, .002), (-.032, -.012), (-.028, -.014)]
    v = [(s*g/2, y, zz+z) for y, z in prof for s in (-1, 1)]
    k = len(prof)
    v += [(x, y+.0022, z-.0016) for x, y, z in v]
    f = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(k-1)]
    f = [q[::-1] for q in f]+[tuple(j+2*k for j in q) for q in f]
    m.join(Mesh().add(v, f, STEEL))
    for s in (-1, 1):
        m.join(P.box(.002, .031, .020, STEEL, 0, (s*g/2, -.016, zz+.003)))
        if fine():
            m.join(P.box(.018, .003, .024, STEEL, 0, (s*(g/2+.010), -.0212, zz+.002)).join(P.cyl(.0035, .002, DARK, 8).turned("x", 90).at(s*(g/2+.011), -.0225, zz+.002)))
    # card in a brass frame above it
    lw, lh, lz = min(.165, w*.42), .040, min(h/2-.026, zz+.052)
    if card and fine():
        m.join(card(lw, lh).at(0, -.0195, lz))
        for x, z, a, b in ((0, lh/2, lw+.010, .005), (0, -lh/2, lw+.010, .005), (-lw/2, 0, .005, lh), (lw/2, 0, .005, lh)):
            m.join(P.box(a, .009, b, BRASS, .001, (x, -.0235, lz+z)))
    if fill:
        c = Mesh()
        fill(c, iw-.02, d-.02)
        m.join(c.at(0, d/2, z0+.002))
    return m


# ---------------------------------------------------------------- hand tools
def _extrude(outline, thick, mat, holes=()):
    """Flat shape in the hanging plane: outline of (x, z) points, back on y = 0, `thick` proud of it."""
    pts = [tuple(p) for p in outline]
    if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(pts, pts[1:]+pts[:1])) < 0:
        pts.reverse()
    holes = [list(h) for h in holes]
    m = P.sheet(pts, holes, thick, mat)
    back = P.sheet(pts, holes, 0, mat)
    m.join(back.flipped())
    for loop, out in [(pts, 1)]+[(h, -1) for h in holes]:
        if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(loop, loop[1:]+loop[:1]))*out < 0:
            loop = loop[::-1]
        n = len(loop)
        m.add([(x, z, 0) for x, z in loop]+[(x, z, thick) for x, z in loop], [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], mat)
    return m.turned("x", 90)


def _arc(cx, cz, r, a, b, n=8):
    return [(cx+r*math.cos(math.radians(t)), cz+r*math.sin(math.radians(t))) for t in np.linspace(a, b, n)]


def spanner(l=.22):
    """Combination spanner hung by its ring."""
    r, w, t = l*.075, l*.036, l*.030
    jaw = l*.092
    top = _arc(0, 0, r, -62, 242, 16)
    z = -l+r+jaw
    out = top+[(-w, -r*1.5), (-w*.86, z+jaw*1.2)]+_arc(0, z, jaw, 140, 236, 7)+[(-jaw*.36, z-jaw*.86), (-jaw*.44, z-jaw*.04), (-jaw*.16, z+jaw*.22), (jaw*.30, z+jaw*.10), (jaw*.52, z-jaw*.72)]+_arc(0, z, jaw, -38, 40, 6)+[(w*.86, z+jaw*1.2), (w, -r*1.5)]
    m = _extrude(out, t, TOOL, [_arc(0, 0, r*.60, 0, 330, 12)])
    return m.at(0, 0, -r*.58)


def screwdriver(l=.24, mat=RED, cross=False):
    """Screwdriver hung by its shoulder, blade down."""
    g = l*.42
    prof = [(0, g), (.008, g-.001), (.013, g-.008), (.0155, g*.72), (.0150, g*.42), (.0105, g*.20), (.0135, g*.08), (.0135, .004), (.007, 0), (.0065, -.004)]
    m = P.lathe(prof[::-1], mat, 12, smooth=True)
    if fine():
        for k in range(6):
            t = math.radians(60*k)
            m.join(P.box(.0036, .0018, g*.50, BLACK, 0, (0, -.0150, g*.55)).turned("z", math.degrees(t)))
    m.join(P.cyl(.0036, l-g-.010, CHROME, 8).at(0, 0, -(l-g-.006)))
    if cross:
        m.join(P.cyl(.0012, .010, DARK, 6, r2=.0036).at(0, 0, -(l-g)+.0002))
    else:
        m.join(P.box(.0085, .0014, .012, CHROME, 0, (0, 0, -(l-g)+.006)))
    return m.at(0, -.016, 0)


def hammer(l=.31):
    """Ball pein hammer hung by its head on two pegs."""
    m = P.lathe([(.0125, -l+.03), (.0165, -l+.036), (.0170, -l+.10), (.0135, -l*.50), (.0110, -.035), (.0120, .012)], ASH, 14, True, True).moved(np.diag([.74, 1, 1, 1.0]))
    m = m.turned("z", 90)
    head = P.lathe([(.0140, -.052), (.0160, -.050), (.0160, -.036), (.0125, -.030), (.0125, -.022), (.0165, -.014), (.0165, .014), (.0110, .024)]+[(.0135*math.cos(t), .038+.0135*math.sin(t)) for t in np.linspace(-.9, 1.57, 7)], TOOL, 18, True)
    m.join(head.turned("y", 90)).join(P.box(.008, .016, .004, DARK, 0, (0, 0, .017)))
    return m.at(0, -.0175, .0195)


def mallet(l=.29):
    """Soft mallet with a black rubber head, hung by it on two pegs."""
    m = P.lathe([(.0120, -l+.03), (.0150, -l+.036), (.0145, -l*.6), (.0110, -.03), (.0110, 0)], ASH, 12, True, True)
    m.join(P.lathe([(.0270, -.050), (.0300, -.047), (.0300, .047), (.0270, .050)], "rubber", 20, True, True).turned("y", 90))
    for s in (-1, 1):
        m.join(P.lathe([(.0302, -.004), (.0310, -.003), (.0310, .003), (.0302, .004)], YELLOW, 20).turned("y", 90).at(s*.026, 0, 0))
    return m.at(0, -.031, .033)


def pliers(l=.19, grip=RED, cutter=False):
    """Pliers hung by their open handles, jaws up. cutter: short side-cutting jaws."""
    t = .010
    j = l*(.20 if cutter else .30)
    m = Mesh()
    for s in (-1, 1):
        if cutter:
            head = [(0, -.004), (s*.0165, -.006), (s*.019, j*.40), (s*.010, j*.86), (s*.0012, j)]
        else:
            head = [(0, -.004), (s*.0145, -.006), (s*.0135, j*.35), (s*.0075, j*.94), (s*.0060, j), (s*.0008, j)]
        m.join(_extrude(head, t, TOOL).at(0, -.003, 0))
        h = l-j
        path = [(s*.006, -.008, .002), (s*.0135, -.008, -h*.22), (s*.0255, -.008, -h*.58), (s*.0225, -.008, -h*.98)]
        m.join(P.tube(path, .0050, TOOL, 6, .02))
        a = np.array(path[1])
        m.join(P.tube([a+(np.array(path[2])-a)*.25, path[2], path[3]], .0076, grip, 8, .02))
        m.join(P.lathe([(.0076, -.002), (.0060, .003), (0, .004)], grip, 9).moved(P.between(path[3], np.array(path[3])+(np.array(path[3])-path[2]))))
        if not cutter and fine():
            for k in range(5):
                m.join(P.box(.004, .0006, .0012, DARK, 0, (s*.0028, -.0132, j*(.45+.1*k))))
    m.join(P.lathe([(.0105, 0), (.0105, .012), (.0085, .014), (0, .014)], shade(TOOL, .85), 16, True).turned("x", 90).at(0, -.001, 0))
    return m.join(P.cyl(.0035, .002, DARK, 8).turned("x", 90).at(0, -.015, 0)).at(0, 0, .0135)


def torque_wrench(l=.40):
    """Click torque wrench hung by its square drive, knurled grip down."""
    m = P.cyl(.0092, l*.60, CHROME, 14).at(0, 0, -l*.66)
    m.join(P.lathe([(.0110, -l), (.0145, -l+.004), (.0150, -l+.10), (.0130, -l+.112), (.0130, -l+.135), (.0092, -l+.138)], DARK, 18, True))
    if fine():
        for k in range(9):
            m.join(P.lathe([(.0150, 0), (.0158, .002), (.0150, .004)], DARK, 18).at(0, 0, -l+.012+.010*k))
        m.join(P.box(.008, .0008, .055, WHITE, 0, (0, -.0095, -l*.60))).join(P.box(.0012, .0012, .055, RED, 0, (0, -.0097, -l*.60)))
    m.join(P.lathe([(.017, 0), (.0195, .003), (.0195, .015), (.017, .018)], TOOL, 20, True, True).turned("x", 90).at(0, .009, .004))
    m.join(P.box(.0125, .014, .0125, TOOL, .001, (0, -.015, .004))).join(P.box(.004, .003, .014, DARK, 0, (0, -.0105, -.014)))
    return m.at(0, -.0095, -.012)


def adjustable(l=.25):
    """Adjustable spanner hung by the hole in its handle, jaws down."""
    w, t = l*.052, .011
    z = -l+.050
    out = _arc(0, 0, w, 0, 180, 9)+[(-w*.72, -l*.30), (-w*.72, z+.040), (-.026, z+.012), (-.030, z-.012), (-.022, z-.040), (-.010, z-.040), (-.010, z-.006), (.016, z-.006), (.024, z+.016), (w*.72, z+.044), (w*.72, -l*.30)]
    m = _extrude(out, t, TOOL, [_arc(0, 0, w*.48, 0, 324, 10)])
    m.join(_extrude([(.006, z-.040), (.018, z-.040), (.026, z-.012), (.026, z-.002), (.006, z-.002)], t, shade(TOOL, .9)).at(0, -.0005, 0))
    m.join(P.lathe([(.0075, -.008), (.0085, -.006), (.0085, .006), (.0075, .008)], DARK, 14, True, True).turned("y", 90).at(.012, -t/2, z+.008))
    return m.at(0, 0, -w*.46)


def hacksaw(l=.36):
    """Hacksaw hung by its frame, blade down."""
    m = P.tube([(-l*.36, 0, -.100), (-l*.36, 0, -.004), (l*.40, 0, -.004), (l*.40, 0, -.100)], .0055, STEEL, 9, .025)
    m.join(P.box(l*.76, .0009, .0125, shade(TOOL, .75), 0, (l*.02, 0, -.098)))
    for x in (-l*.36, l*.40):
        m.join(P.cyl(.0060, .016, TOOL, 8).turned("x", 90).at(x, .008, -.098))
    m.join(P.tube([(-l*.36, 0, -.060), (-l*.40, 0, -.064), (-l*.455, 0, -.088), (-l*.475, 0, -.160)], .0125, RED, 10, .03))
    m.join(P.tube([(-l*.36, 0, -.098), (-l*.44, 0, -.106)], .0085, RED, 8))
    return m.at(-l*.02, -.0135, .0015)


def hex_keys(n=8):
    """Hex keys in a folding steel holder, hung by the holder."""
    m = P.box(.150, .016, .022, RED, .003, (0, -.010, -.004))
    for i in range(n):
        x, l, r = -.062+.0177*i, .150-.012*i, .0042-.00035*i
        m.join(P.tube([(x, -.010, -.010), (x, -.010, -l), (x+.022, -.010, -l-.001)], r, DARK, 6, .008))
    return m


def socket_rail(n=9):
    """Sockets by size on a steel rail, with the ratchet that drives them."""
    m = P.box(.36, .004, .030, STEEL, .001, (0, -.002, -.010))
    for i in range(n):
        r = .0095+.0013*i
        x = -.160+.0365*i+.0004*i*i
        m.join(P.lathe([(r*.84, 0), (r, .014), (r, .036), (r*.68, .036), (r*.66, .024), (0, .024)], CHROME, 10).turned("x", 90).at(x, -.004, -.010))
    q = P.lathe([(.016, 0), (.019, .003), (.019, .016), (.016, .019)], TOOL, 18, True, True).turned("x", 90).at(-.150, -.003, -.078)
    q.join(P.tube([(-.135, -.012, -.078), (-.06, -.012, -.078), (.0, -.012, -.078)], .0062, CHROME, 9))
    q.join(P.lathe([(.0085, 0), (.0110, .006), (.0120, .06), (.0100, .115), (.006, .120)], BLACK, 12, True, True).turned("y", 90).at(-.005, -.012, -.078))
    for x in (-.110, .080):
        q.join(P.tube([(x, 0, -.090), (x, -.012, -.092), (x, -.028, -.088), (x, -.028, -.072)], .0025, CHROME, 6, .008))
    return m.join(q)


def tape_roll(mat=INK, r=.052):
    """Roll of tape on a hook."""
    return P.lathe([(r*.66, .001), (r*.98, .001), (r, .003), (r, .022), (r*.98, .024), (r*.66, .024), (r*.62, .023), (r*.62, .002), (r*.66, .001)], mat, 26).turned("x", 90).at(0, 0, -r*.63)


def coil(mat=pal("#C08A2A", .7), r=.085, turns=4, wire=.0060):
    """Coil of cable on a hook, tied in two places."""
    m = Mesh()
    for k in range(turns):
        q = r*(1+.06*math.sin(2.4*k))
        a = np.linspace(0, 2*math.pi, 21)[:-1]
        pts = [(q*.86*math.sin(t), -.008-.0085*(k % 3)-.002*math.sin(3*t+k), -r+q*math.cos(t)*1.12+.003*k) for t in a]
        m.join(P.tube(pts+[pts[0]], wire, mat, 5))
    for s in (-1, 1):
        m.join(P.box(.020, .034, .010, BLACK, .003, (s*r*.80, -.016, -r)))
    return m


def outline(tool, grow=.007, step=.010):
    """The painted shadow of a hanging tool: flat strips a little bigger than the tool, facing -Y on y = 0."""
    v = np.asarray(tool.v)
    lines = []
    for f in tool.f:
        i = f[0]
        lines += [(i[k], i[(k+1) % len(i)]) for k in range(len(i))]
    a, b = v[[p for p, _ in lines]], v[[q for _, q in lines]]
    n = 24
    pts = np.concatenate([a+(b-a)*t for t in np.linspace(0, 1, n)])[:, [0, 2]]
    lo, hi = pts[:, 1].min()-grow, pts[:, 1].max()+grow
    zs = np.linspace(lo, hi, max(4, int((hi-lo)/step)))
    rows = []
    for z in zs:
        near = pts[abs(pts[:, 1]-z) < grow+step*.3]
        if len(near):
            pinch = grow*(1-.55*max(0, 1-min(z-lo, hi-z)/grow))
            rows.append((near[:, 0].min()-pinch, near[:, 0].max()+pinch, z))
    out = [(x0, 0, z) for x0, _, z in rows]+[(x1, 0, z) for _, x1, z in rows]
    k = len(rows)
    return Mesh().add(out, [(i, k+i, k+i+1, i+1) for i in range(k-1)], pal("#D9D4C4", .8))


def hook(stand=.034, r=.0028):
    """Bent wire hook for a pegboard, its root at the origin."""
    return P.tube([(0, .002, 0), (0, -stand+.006, -.001), (0, -stand, .003), (0, -stand-.001, .012)], r, CHROME, 5).join(P.box(.011, .0022, .020, CHROME, 0, (0, -.001, .002)))


def tool_board(w, h, tools, mat=pal("#2C5648", .55)):
    """Tool wall: a framed board centred on X and Z, back on y = 0. tools: (mesh, x, z of its peg, [peg xs]) in board axes."""
    m = P.box(w, .012, h, mat, .003, (0, -.006, 0))
    for x, z, a, b in ((0, h/2, w+.024, .024), (0, -h/2, w+.024, .024), (-w/2, 0, .024, h), (w/2, 0, .024, h)):
        m.join(P.box(a, .022, b, STEEL, .003, (x, -.011, z)))
    if fine():
        for x in (-w/2, 0, w/2):
            for z in (-h/2, h/2):
                m.join(_hex(.007, .006).turned("x", 90).at(x, -.022, z))
    for tool, x, z, *pegs in tools:
        m.join(outline(tool).at(x, -.0126, z))
        m.join(tool.at(x, -.0145, z))
        for dx in (pegs[0] if pegs else (0,)):
            m.join(hook().at(x+dx, -.012, z))
    return m
