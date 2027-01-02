"""Tern outside: hull, wings, engines, legs, doors, cab and everything that folds."""
import math
import sys
import numpy as np
import bpy  # noqa: F401  (makes mathutils importable)
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from shipkit import Mesh, T, chain, detail, fine, parts as K, prims as P, rot, seg
from shipkit.mats import BLACK, DARK, GREY, RED, STEEL, WHITE, YELLOW, COPPER, pal
from . import fits
from .dims import *
from .paint import PATCHES, STEPS, FIN_ENDS, FIN_ROWS, POD_ENDS, WING_ENDS, WING_ROWS, belly_z, colour_hull, paint, panel_lines

TRIM, PALE = pal("#6B655E", .55), pal(OFFWHITE, .5)
WELL, INNER = pal("#4D4B47", .7), pal("#B9B4A6", .5)


def grip(length=.25, mat=YELLOW, r=.014, stand=.05):
    """Grab handle like the one in fittings, but with no bolted feet: she has dozens, and they would use up her triangles."""
    h = length/2
    return P.tube([(-h, 0, 0), (-h, 0, stand), (h, 0, stand), (h, 0, 0)], r, mat, 7, min(.03, stand*.7))


def on_hull(s, q, out=0.0):
    """Frame on the skin: z out of the hull, x towards the nose."""
    p, n = np.array(HULL.point(s, q, out)), np.array(HULL.point(s, q, out+.2))
    z = (n-p)/np.linalg.norm(n-p)
    x = np.array([0, 1.0, 0])-z*z[1]
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, p
    return m


# ------------------------------------------------------------------ wing shape
_LE_X, _LE_S = np.array([x for _, x in WING_LE]), np.array([s for s, _ in WING_LE])
def le_s(x): return float(np.interp(x, _LE_X, _LE_S))
def le_x(s): return float(np.interp(-s, -_LE_S, _LE_X))
def thick(x, s): return float(np.interp(s, [3.7, 14, 20], [.46, .46, .36]))*float(np.interp(x, [2.5, 6, 11.5], [1, .95, .5]))*float(np.interp(s, [2.1, 3.7], [.12, 1]))
def mid(x, s): return float(np.interp(s, [10, 22], [-2.35, -2.40]))+max(0, x-3.5)*.035
def top(x, s): return mid(x, s)+thick(x, s)/2
def bot(x, s): return mid(x, s)-thick(x, s)/2

FOLD_X = 8.2
FLAP_IN, FLAP_OUT, FLAP_S = (5.0, 7.95), (8.45, 10.5), 3.7
PANELS = [(4.3, 6.3), (6.4, 8.4), (8.5, 10.5)]
PANEL_X = (5.35, 7.65)
GEAR_BAY = (5.35, 8.45, 3.22, 4.28)                    # s0, s1, x0, x1
LIFT_ROOF = -2.08                                      # under the lowest of the tank pods, which pass over the rear bays
def lift_bay(s, x): return (s-.92, s+.92, x-.34, x+.34)


def sheet(outline, holes, z, mat, uv, up, step=.75):
    """Flat-ish skin over an (x, s) outline with holes, following height z(x, s).
    A hole is (s0, s1, x0, x1) or a list of (x, s) points."""
    step *= (1, 1.8, 5)[detail()]
    pts, edges = [], []
    def loop(q, sub):
        start = len(pts)
        for (x0, s0), (x1, s1) in zip(q, q[1:]+q[:1]):
            n = max(1, int(math.hypot(x1-x0, s1-s0)/sub))
            pts.extend((x0+(x1-x0)*t/n, s0+(s1-s0)*t/n) for t in range(n))
        edges.extend((i, i+1) for i in range(start, len(pts)-1))
        edges.append((len(pts)-1, start))
    loop(outline, step)
    rects = [h if isinstance(h, list) else [(h[2], h[0]), (h[3], h[0]), (h[3], h[1]), (h[2], h[1])] for h in holes]
    for r in rects:
        loop(r, step)
    a = np.array(outline)
    def inside(x, s, poly):
        c = False
        for (x0, y0), (x1, y1) in zip(poly, poly[1:]+poly[:1]):
            if (y0 > s) != (y1 > s) and x < (x1-x0)*(s-y0)/(y1-y0)+x0:
                c = not c
        return c
    near = np.array(pts)
    for x in np.arange(a[:, 0].min()+step/2, a[:, 0].max(), step):
        for s in np.arange(a[:, 1].min()+step/2, a[:, 1].max(), step):
            if inside(x, s, outline) and np.min(np.hypot(near[:, 0]-x, near[:, 1]-s)) > step*.45:
                pts.append((x, s))
    v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-5)
    m, keep = Mesh(), []
    for t in f:
        c = sum((v[i] for i in t), Vector((0, 0)))/len(t)
        if inside(c.x, c.y, outline) and not any(inside(c.x, c.y, r) for r in rects):
            p = [v[i] for i in t]
            ccw = (p[1]-p[0]).cross(p[2]-p[0]) > 0
            keep.append(tuple(t) if ccw == up else tuple(t)[::-1])
    return m.add([(p.x, Y(p.y), z(p.x, p.y)) for p in v], keep, mat, [uv(p.y, p.x) for p in v] if uv else None, smooth=True)


def sweep(points, radii, mat, n=12):
    """Pipe of changing thickness: the tiled leading edges."""
    n = seg(n, 6)
    p = [np.array(q, float) for q in points]
    v, up = [], None
    for i, (c, r) in enumerate(zip(p, radii)):
        d = p[min(i+1, len(p)-1)]-p[max(i-1, 0)]
        d /= np.linalg.norm(d)
        up = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)) if up is None else up-d*np.dot(up, d)
        up /= np.linalg.norm(up)
        w = np.cross(d, up)
        v += [tuple(c+r*(math.cos(t)*up+math.sin(t)*w)) for t in np.linspace(0, 2*math.pi, n, endpoint=False)]
    d = np.r_[0, np.cumsum([np.linalg.norm(b-a) for a, b in zip(p, p[1:])])]/1.6     # tiles follow the edge
    u = lambda i, k: (d[i], 2*math.pi*max(radii)*k/n/1.6)
    m = Mesh().add(v, [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(p)-1) for k in range(n)], mat,
                   [[u(i, k), u(i, k+1), u(i+1, k+1), u(i+1, k)] for i in range(len(p)-1) for k in range(n)], smooth=True)
    m.f.append((tuple(range(n))[::-1], mat, False, None))
    m.f.append((tuple(range((len(p)-1)*n, len(p)*n)), mat, False, None))
    return m


def well(s0, s1, x0, x1, z0, z1, mat=WELL):
    """Open-bottomed box seen from below: the inside of a bay in the belly."""
    return P.box(x1-x0, s1-s0, z1-z0, mat).flipped().at((x0+x1)/2, Y((s0+s1)/2), (z0+z1)/2)


def open_bay(s0, s1, x0, x1, skin, roof, rim=.10, mat=WELL):
    """A bay in the belly that ends exactly at the skin, however it curves. skin: height of the belly at (x, s).
    Its lowest edge is dark, so that the gaps round shut doors stay dark."""
    n = max(1, math.ceil((s1-s0)/.25))
    ring = [(x1, s) for s in np.linspace(s0, s1, n+1)]+[(x0, s) for s in np.linspace(s1, s0, n+1)]
    k = len(ring)
    v = [(x, Y(s), z) for up in (0, rim, None) for x, s in ring for z in (roof if up is None else skin(x, s)+up,)]
    m = Mesh().add(v, [(i+k*r, i+k*(r+1), (i+1) % k+k*(r+1), (i+1) % k+k*r) for r in (0,) for i in range(k)], DARK)
    m.add(v, [(i+k, i+2*k, (i+1) % k+2*k, (i+1) % k+k) for i in range(k)], mat)
    m.add(v[2*k:], [tuple(range(k))[::-1]], mat)
    if fine() and roof-skin(x0, s0) > 1:                                   # frames up the walls and a pipe along them
        for x, sg in ((x0, 1), (x1, -1)):
            for s in np.linspace(s0+.12, s1-.12, max(2, round((s1-s0)/.42))):
                z = skin(x, s)+rim+.02
                m.join(P.box(.05, .045, roof-z, INNER, 0, (x+sg*.025, Y(s), (roof+z)/2)))
            m.join(P.tube([(x+sg*.075, Y(s0+.06), roof-.32), (x+sg*.075, Y(s1-.06), roof-.32)], .018, STEEL, 8))
    return m


def without(m, lo, hi):
    """The mesh without what lies inside a box."""
    planes = [(tuple(g*np.eye(3)[i]), g*q[i]) for g, q in ((1, lo), (-1, hi)) for i in range(3)]
    for mat in {f[1] for f in m.f}:
        K.cut(m, "gone", *planes, only=mat)
    m.f = [f for f in m.f if f[1] != "gone"]
    return m


def drop_faces(m, want):
    """Remove faces whose normal matches want (one of the six directions)."""
    v = np.asarray(m.v)
    keep = []
    for f in m.f:
        n = np.cross(v[f[0][1]]-v[f[0][0]], v[f[0][2]]-v[f[0][0]])
        if np.dot(n/np.linalg.norm(n), want) < .9:
            keep.append(f)
    m.f = keep
    return m


def _inside(x, s, poly):
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:]+poly[:1]):
        if (y0 > s) != (y1 > s) and x < (x1-x0)*(s-y0)/(y1-y0)+x0:
            c = not c
    return c


def panel_well(w, ln, deep=.28):
    """What a heat panel lies over: a pale tray with the pipes that feed it. The skin is at z = 0. No bare metal, which is black in space."""
    m = drop_faces(P.box(w, ln, deep+.02, INNER).flipped().at(0, 0, .01-deep/2), np.array([0, 0, -1.0]))
    if detail() == 2:
        return m
    pipe, z = pal("#A0643F", .5), .055-deep
    for y in (-ln/2+.14, ln/2-.14):                                        # one pipe in, one out
        m.join(P.tube([(-w/2, y, z+.02), (w/2-.12, y, z+.02)], .036, pipe, 6))
    for x in np.linspace(-w/2+.24, w/2-.2, 6 if fine() else 4):
        m.join(P.tube([(x, -ln/2+.14, z), (x, ln/2-.14, z)], .024, pipe, 5))
    for y in (-ln/6, ln/6):                                                # clamps across them
        m.join(P.box(w-.24, .06, .07, DARK).at(0, y, z))
    if fine():
        m.join(P.cyl(.06, .05, RED, 6).at(-w/2+.12, ln/2-.14, z+.06))
    return m


def blister():
    """Cover round a lift engine, one unit long each way: blunt in front, clear of the cargo ramp and of the covers below."""
    prof = [(0, -1), (.35, -.93), (.72, -.62), (.95, -.25), (1, 0), (.99, .2), (.94, .38), (.86, .485), (.5, .503), (0, .505)]
    m = P.lathe(prof, PALE, 20)
    if not fine():
        return m
    z, r = np.array([b for _, b in prof[:-2]]), np.array([a for a, _ in prof[:-2]])
    at = lambda t, h, up=.004: ((np.interp(h, z, r)+up)*math.cos(t), (np.interp(h, z, r)+up)*math.sin(t), h)
    gap, corner = pal("#1D1B18", .8), np.linspace(math.pi*.9, 2.1*math.pi, 13)   # the half that stands out of the wing
    step, stops = corner[1]-corner[0], [-.90, -.62, -.25, 0, .2, .38, .47]
    for h in (-.62, 0, .38):                                               # panel gaps round it, following its flat sides
        for t0, t1 in zip(corner, corner[1:]):
            m.add([at(t0, h-.0016), at(t1, h-.0016), at(t1, h+.0016), at(t0, h+.0016)], [(0, 1, 2, 3)], gap)
    for t in corner[[2, 4, 8, 10]]:                         # and along it
        for h0, h1 in zip(stops, stops[1:]):
            m.add([at(t-.006, h0), at(t+.006, h0), at(t+.006, h1), at(t-.006, h1)], [(0, 1, 2, 3)], gap)
    for h in (-.60, -.02, .02, .36, .40):                                  # screws, as flat dots because the cover is stretched
        for t in (corner[:-1, None]+np.array([.08, .234])).ravel():
            c0 = corner[int((t-corner[0])/step)]
            f = (t-c0)/step
            p, q = np.array(at(c0, h, .005)), np.array(at(c0+step, h, .005))
            o, u = p+(q-p)*f, (q-p)/np.linalg.norm(q-p)
            m.add([o+u*.016*math.cos(k)+np.array([0, 0, .0042*math.sin(k)]) for k in np.linspace(0, 2*math.pi, 4, endpoint=False)], [(0, 1, 2, 3)], STEEL)
    m.join(P.box(1.12, .50, .008, STEEL, 0, (0, -.40, .507))).join(P.box(1.04, .42, .004, "throat", 0, (0, -.40, .5125)))   # air inlet in the blunt end
    for u in np.linspace(.23, .57, 5):
        m.join(P.box(1.04, .035, .012, STEEL, 0, (0, -u, .514)))
    return m


def wing_lines(outline, holes, more=()):
    """Panel gaps on the wing top, and the orange surround of the heat panels."""
    m = Mesh()
    if not fine():
        return m
    ok = lambda x, s: _inside(x, s, outline) and not any(a-.05 < s < b+.05 and c-.05 < x < d+.05 for a, b, c, d in [*holes, *more])
    def strip(x0, x1, s0, s1, mat, up=.004):
        m.add([(x, Y(s), top(x, s)+up) for x, s in ((x0, s0), (x1, s0), (x1, s1), (x0, s1))], [(0, 1, 2, 3)], mat)
    gap, e = pal("#1D1B18", .8), .003
    for s in WING_ENDS[1:-1]:
        for x in np.arange(2.7, 11.5, .3):
            if ok(x-.08, s) and ok(x+.38, s):
                strip(x, x+.3, s-e, s+e, gap)
    for x in WING_ROWS[1:-1]:
        for s in np.arange(2.2, 30, .3):
            if ok(x, s-.08) and ok(x, s+.38):
                strip(x-e, x+e, s, s+.3, gap)
    if holes:
        a, b, c, d = min(h[0] for h in holes)-.09, max(h[1] for h in holes)+.09, PANEL_X[0]-.09, PANEL_X[1]+.09
        for s0 in np.arange(a, b, .3):
            for x in (c, d):
                strip(x-.018, x+.018, s0, min(b, s0+.3), pal("#B5502C", .5), .005)
        for x0 in np.arange(c, d, .3):
            for s in (a, b):
                strip(x0, min(d, x0+.3), s-.018, s+.018, pal("#B5502C", .5), .005)
    return m


def wing(ship, art, side):
    """One wing. Built to starboard, then mirrored for port."""
    name = "right" if side > 0 else "left"
    put = lambda m: m if side > 0 else m.mirrored()
    uv = art["wing"].uv
    IN = 2.3
    lift = [lift_bay(s, abs(x)) for n, x, s in LIFT_ENGINES if x*side > 0]
    xs = (2.55, 3.15, 3.75, 4.25, 4.9, 5.7, 7.1)
    inner = [(IN, 2.1), (FLAP_IN[0], 2.1), (FLAP_IN[0], FLAP_S), (FLAP_IN[1], FLAP_S), (FLAP_IN[1], 2.1), (FOLD_X-.01, 2.1),
             (FOLD_X-.01, le_s(FOLD_X))]+[(x, le_s(x)) for x in xs[::-1]]+[(IN, 31.4)]
    m = sheet(inner, [(a, b, *PANEL_X) for a, b in PANELS]+lift+fits.wing_holes(), top, "paint", uv, True)     # the lift engines stand up through it, under a blister or a tank pod
    green = lambda g, ox=0, oy=0: K.cut(g, "paint:"+DGREEN, ((1, 0, 0), 9.7-ox), ((-1, 0, 0), -10.7+ox), ((0, -1, 0), -Y(9.5)+oy))
    m.join(wing_lines(inner, [(a, b, *PANEL_X) for a, b in PANELS], fits.wing_holes()))
    m.join(sheet(inner, lift+[GEAR_BAY], bot, "tile", None, False))
    for a, b in PANELS:
        m.join(panel_well(PANEL_X[1]-PANEL_X[0], b-a).at(sum(PANEL_X)/2, Y((a+b)/2), top(6.5, 7)))
    for s0, s1, x0, x1 in lift:
        m.join(open_bay(s0, s1, x0, x1, bot, LIFT_ROOF, .05))
        sm = (s0+s1)/2
        if sm > 20:                                                        # blister that houses the bells, left out where the bay is
            m.join(without(blister().moved(chain(T((x0+x1)/2, Y(sm-.12), -2.16), np.diag([.50, 1.9, .36, 1]), rot("x", -90))),
                           (x0, Y(s0), -9), (x1, Y(s1), LIFT_ROOF)))
        for k in (-.6, 0, .6):
            m.join(P.bell(.26, .34, hoops=3, n=18).at((x0+x1)/2, Y(sm+k), -2.46))
    s0, s1, x0, x1 = GEAR_BAY
    m.join(open_bay(s0, s1, x0, x1, bot, -1.1))
    if fine():                                                             # pipes and ribs in the bay
        for s in np.arange(s0+.4, s1, .55):
            m.join(P.box(x1-x0, .05, .08, YELLOW, .01, ((x0+x1)/2, Y(s), -1.16)))
        m.join(P.tube([(x0+.08, Y(s0+.1), -1.3), (x0+.08, Y(s1-.1), -1.3)], .03, RED, 8))
        m.join(P.tube([(x0+.08, Y(s0+.1), -1.42), (x0+.08, Y(s1-.1), -1.42)], .02, STEEL, 8))
    # flap cove, trailing edge closing strip
    m.join(P.box(FLAP_IN[1]-FLAP_IN[0], .02, thick(6, 3.7)*.9, DARK, 0, (sum(FLAP_IN)/2, Y(FLAP_S), mid(6.5, 3.7))))
    # leading edge: grey tile segments
    pts = [(IN, 31.9)]+[(x, s) for s, x in WING_LE if x < FOLD_X]+[(FOLD_X-.02, le_s(FOLD_X))]
    m.join(sweep(*_edge(pts), "tilegrey"))
    ship.outside.join(put(m))

    # folding tip
    piv = (side*FOLD_X, Y(7), top(FOLD_X, 7))                               # folded about its upper edge, or its root turns into the wing
    tip = ship.part(f"panel_tip_{name}", piv)
    out = [(FOLD_X+.01, 2.1), (FLAP_OUT[0], 2.1), (FLAP_OUT[0], FLAP_S-.4), (FLAP_OUT[1], FLAP_S-.4), (FLAP_OUT[1], 2.1), (10.75, 2.15), (11.2, 2.5), (11.45, 3.2),
           (11.35, 5), (10.6, 7), (9.0, 9.5), (FOLD_X+.01, le_s(FOLD_X))]
    t = green(sheet(out, [], top, "paint", uv, True)).join(wing_lines(out, [])).join(sheet(out, [], bot, "tile", None, False))
    t.join(P.box(.02, le_s(FOLD_X)-2.2, .36, DARK, 0, (FOLD_X+.02, Y((le_s(FOLD_X)+2.2)/2), mid(8.2, 6))))
    t.join(sweep(*_edge([(FOLD_X+.02, le_s(FOLD_X)), (9.0, 9.5), (9.9, 8.1), (10.6, 7), (11.1, 5.85), (11.38, 5), (11.5, 3.9), (11.42, 3.1), (11.15, 2.5), (10.75, 2.15)]), "tilegrey"))
    t.join(P.nav_light("lightgreen" if side > 0 else "lightred", .06).moved(chain(T(11.55, Y(4.2), mid(11.4, 4)), rot("y", 90))))
    tip.join(put(t).at(*[-c for c in piv]))
    ship.moves(tip, "wingtips", turn=-side*105, axis="y")
    ship.lamp(f"light_nav_{name}", (side*11.65, Y(4.2), mid(11.4, 4)), "#54F08A" if side > 0 else "#FF3A26", .6, 5, "nav")

    # flaps: one inboard on the wing, one on the tip. A positive flap value is trailing edge up, as the flight model sends it
    for nm, (x0, x1), hs, parent, pv in (("in", FLAP_IN, FLAP_S-.03, "hull", (0, 0, 0)), ("out", FLAP_OUT, FLAP_S-.43, tip.name, piv)):
        zc = mid((x0+x1)/2, hs)
        h = (side*(x0+x1)/2, Y(hs), zc)
        fl = ship.part(f"flap_{name}_{nm}", h, parent)
        w, hx = x1-x0-.03, thick((x0+x1)/2, hs)/2
        g = [(0, hx), (-(hs-2.1), .02), (-(hs-2.1), -.02), (0, -hx), (.10, -hx*.6), (.14, 0), (.10, hx*.6)]
        a = Mesh()
        n = len(g)
        a.add([(sx*w/2, y, z) for sx in (-1, 1) for y, z in g], [], DARK)
        ph = lambda k: uv(hs+g[k][0], x0)
        for k in range(n):
            j = (k+1) % n
            mat = "paint" if k == 0 else "tile" if k == 2 else "tilegrey"
            u = [uv(max(2.02, hs+g[i][0]), xx) for i, xx in ((k, x1), (k, x0), (j, x0), (j, x1))] if mat == "paint" else None
            a.f.append(((n+k, k, j, n+j), mat, False, u))
        a = green(a, (x0+x1)/2, Y(hs)) if nm == "out" else a
        a.f.append((tuple(range(n)), "tilegrey", False, None))
        a.f.append((tuple(range(n, 2*n))[::-1], "tilegrey", False, None))
        if fine():
            for x in (-w*.3, w*.3):                                       # hinge fairings underneath
                a.join(P.box(.10, .34, .10, TRIM, .03, (x, -.13, -hx-.03)))
                fixed = P.box(.12, .40, .11, TRIM, .03, (x+(x0+x1)/2, Y(hs)+.22, zc-hx-.03))    # its front half stays on the wing, or it would come up through the top
                fixed = fixed if side > 0 else fixed.mirrored()
                (ship.outside if nm == "in" else tip).join(fixed.at(*[-c for c in pv]))
        fl.join(a if side > 0 else a.mirrored())
        ship.moves(fl, f"flap_{name}", turn=-math.degrees(1), axis="x")

    # heat panels fold up out of the wing top
    for i, (a, b) in enumerate(PANELS):
        hz = top(PANEL_X[0], (a+b)/2)
        pv = (side*PANEL_X[0], Y((a+b)/2), hz)
        pa = ship.part(f"panel_heat_{name}_{i+1}", pv)
        w, ln, slope = PANEL_X[1]-PANEL_X[0]-.03, b-a-.03, math.degrees(math.atan2(top(PANEL_X[1], 7)-top(PANEL_X[0], 7), w))
        g = P.box(w, ln, .05, TRIM, .008, (w/2+.015, 0, -.03))
        o = lambda x, s: uv(s, x)
        g.add([(.015, -ln/2, -.003), (w+.015, -ln/2, -.003), (w+.015, ln/2, -.003), (.015, ln/2, -.003)], [(0, 1, 2, 3)], "paint",
              [o(PANEL_X[0], a), o(PANEL_X[1], a), o(PANEL_X[1], b), o(PANEL_X[0], b)])
        if detail() < 2:                                                  # radiator face underneath
            for x in np.linspace(.15, w-.1, 12 if fine() else 5):
                g.join(P.box(.05, ln-.16, .03, COPPER, .006, (x, 0, -.07)))
            for y in (-ln/2+.06, ln/2-.06):
                g.join(P.rod((.1, y, -.07), (w-.05, y, -.07), .025, STEEL, 8))
        g = g.turned("y", -slope)
        pa.join(g if side > 0 else g.mirrored())
        ship.moves(pa, "panels", turn=-side*100, axis="y", start=.1*i, end=.8+.1*i)

    # lift engine covers, two halves each
    for (n, x, s), (s0, s1, x0, x1) in zip([l for l in LIFT_ENGINES if l[1]*side > 0], lift):
        for k, (hx, sg) in enumerate(((x0, 1), (x1, -1))):
            z = bot(3.6, s)
            d = ship.part(f"panel_lift_{n}_{'ab'[k]}", (side*hx, Y(s), z))
            g = P.box(.33, s1-s0-.02, .035, "tile", 0, (sg*.17, 0, .018))
            d.join(g if side > 0 else g.mirrored())
            ship.moves(d, "lift", turn=side*sg*100, axis="y")
        ship.engine(f"engine_lift_{n}", (x, Y(s), -2.48), (0, 0, -1), .45, "lift", bay="lift")

    # main leg and its doors
    gx, gs = MAIN_GEAR
    pivot = (side*gx, Y(gs), -1.6)
    leg = ship.part(f"gear_leg_{name}", pivot)
    leg.join(K.leg(-GROUND-1.6, .45, .32, .10, .60))
    K.leg_brace(ship, f"gear_brace_{name}", leg, -GROUND-1.6, .10, (-1.1, .12))
    ship.moves(leg, "gear", turn=90, axis="x", start=.25, end=.9, rest=1)
    ship.foot(f"gear_{name}", (side*gx, Y(gs), GROUND))
    s0, s1, x0, x1 = GEAR_BAY
    for k, (hx, sg) in enumerate(((x0, 1), (x1, -1))):
        d = ship.part(f"gear_door_{name}_{'ab'[k]}", (side*hx, Y((s0+s1)/2), bot(3.7, 7)))
        g = K.flat_door((x1-x0)/2-.006, s1-s0-.02, "tile", INNER)
        d.join(g if side*sg > 0 else g.mirrored())
        ship.moves(d, "gear", turn=side*sg*95, axis="y", start=0, end=.3)


def _edge(pts):
    """Centre line and radii for a leading edge through (x, s) points."""
    a = np.array(pts)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]
    n = (60, 22, 7)[detail()]
    t = np.linspace(0, d[-1], n)
    xs, ss = np.interp(t, d, a[:, 0]), np.interp(t, d, a[:, 1])
    return [(x, Y(s), mid(x, s)) for x, s in zip(xs, ss)], [max(.05, float(np.interp(s, [2.1, 3.7, 14, 20], [.09, .29, .29, .235]))*float(np.interp(x, [2.5, 6, 11.5], [1, .95, .55]))*float(np.interp(s, [29.0, 31.8], [1, .30]))+.012) for x, s in zip(xs, ss)]


# ------------------------------------------------------------------ tail
MOUNT_S, MOUNT_R, WALL_S = 1.12, .60, 1.75                                 # the collar round a main bell, and the wall behind it


def engine_mount(x, z):
    """A collar round the bell and four steering rods from it to the wall behind. Each rod ends in a joint, none in the air."""
    m = P.lathe([(MOUNT_R-.002, -.05), (MOUNT_R+.07, -.045), (MOUNT_R+.07, .045), (MOUNT_R-.02, .05)], K.CAST, 48).moved(chain(T(x, Y(MOUNT_S), z), rot("x", -90)))
    for a in range(4):
        t = math.radians(45+90*a)
        at = lambda r, s: np.array([x+r*math.cos(t), Y(s), z+r*math.sin(t)])
        near, far = at(MOUNT_R+.10, MOUNT_S), at(.84, WALL_S-.09)
        turn = lambda p: chain(T(*p), rot("y", -math.degrees(t)))
        m.join(P.rod(near, far, .030, STEEL, 12)).join(P.rod(near+(far-near)*.30, near+(far-near)*.72, .046, K.CAST, 14))
        for p in (near, far):
            m.join(P.cyl(.062, .13, K.CAST, 16).at(z=-.065).moved(turn(p)))   # joint
        m.join(P.box(.10, .11, .15, DARK, .012).moved(turn(at(MOUNT_R+.09, MOUNT_S))))
        m.join(P.box(.24, .05, .24, DARK, .012).moved(turn(at(.84, WALL_S-.02)))).join(P.box(.12, .09, .13, DARK, .012).moved(turn(at(.84, WALL_S-.07))))
    return m


def pod_tail(r):
    """What closes a tank pod: a dished plate with ribs, a vent and pipe ends. Faces -Z, rim at z = 0."""
    if detail() == 2:
        return P.cyl(r, .06, "darkmetal", 40)
    m = P.lathe([(r*1.01, -.02), (r*.96, -.02), (r*.93, .10), (r*.62, .22), (.30, .26), (0, .26)], "darkmetal", 48)
    v, f = np.asarray(m.v), m.f[len(m.f)//2][0]
    if np.cross(v[f[1]]-v[f[0]], v[f[2]]-v[f[0]])[2] > 0:                  # seen from below
        m = m.flipped()
    for k in range(12):
        m.join(P.box(r*.60, .028, .10, DARK, .006).at(r*.62, 0, .125).turned("z", 30*k))
    m.join(P.lathe([(.30, .27), (.30, .06), (.27, .04), (.24, .06), (.24, .27)], STEEL, 32))
    if fine():
        for k in range(5):
            m.join(P.box(.44, .014, .05, STEEL, .003).at(0, -.16+.08*k, .12))
        m.join(K.bolts([(px, py, -.02) for px, py, _ in K.round_about(r*.985, 24)], .014, .010))
        for a, q in ((200, .055), (228, .040), (250, .055)):               # fill and drain, capped
            px, py = r*.60*math.cos(math.radians(a)), r*.60*math.sin(math.radians(a))
            m.join(P.cyl(q, .20, K.CAST, 16).at(px, py, .03)).join(P.cyl(q*1.25, .04, RED if q > .05 else YELLOW, 6).at(px, py, .0))
    return m


def tail(ship, art):
    out = ship.outside
    ql = HULL.qlines((64, 32, 16)[detail()])
    outer = [HULL.point(1.3, q) for q in ql[:-1]]
    c = np.array([0, 0, .1])
    n = len(outer)
    def ring_at(k, s): return [(p[0]*k, Y(s), c[2]+(p[2]-c[2])*k) for p in outer]
    rings = [ring_at(1, 1.3), ring_at(1.015, 1.18), ring_at(.985, 1.08), ring_at(.93, 1.12), ring_at(.90, 1.75)]
    m = Mesh()
    for a, b in zip(rings, rings[1:]):                                    # rounded metal surround
        m.add(a+b, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], "darkmetal", smooth=True)
    m.add(rings[-1], [tuple(range(n))[::-1]], "darkmetal")
    v = np.asarray(m.v); f = m.f[-1][0]
    if np.cross(v[f[1]]-v[f[0]], v[f[9 % n]]-v[f[0]])[1] > 0:
        m.f[-1] = (f[::-1], *m.f[-1][1:])
    out.join(m)
    for i, (x, z) in enumerate(MAIN_ENGINES):
        out.join(K.bell(.92, 1.62).moved(chain(T(x, Y(0), z), rot("x", -90))))
        ship.engine(f"engine_main_{i+1}", (x, Y(0), z), (0, -1, 0), .92)
        if detail() < 2:
            out.join(engine_mount(x, z))
    # flap under the nozzles
    b = ship.part("flap_body", (0, Y(1.75), -2.36))
    b.join(P.slab([(-2.1, -1.7), (2.1, -1.7), (2.25, -.05), (-2.25, -.05)], -.07, .05, "tile", "tilegrey"))
    ship.moves(b, "flap_body", turn=5, axis="x")                     # more would reach the lower bells

    for side in (1, -1):
        nm = "right" if side > 0 else "left"
        put = lambda g: g if side > 0 else g.mirrored()
        # tank pods
        d, pr, reg = POD, [], art["pod"]
        pr = [(.80, 1.05), (.98, 1.08), (1.0, 1.25), (1.0, 1.9), (1.0, 2.05), (1.0, 8.35), (1.0, 8.55), (1.0, 8.6)]+[(math.sqrt(max(0, 1-t*t)), 8.6+2.6*t) for t in np.linspace(.12, 1, (12, 6, 4)[detail()])]
        prof = [(r*d["r"], s) for r, s in pr]
        g = P.lathe(prof, ["paint:"+DGREEN if i in (3, 5) else "paint" for i in range(len(prof)-1)], 48, uv=lambda i, t: reg.uv(prof[i][1], t))
        g = g.moved(chain(T(d["x"], Y(0), d["z"]), rot("x", -90)))
        g.join(pod_tail(d["r"]*.82).moved(chain(T(d["x"], Y(1.08), d["z"]), rot("x", -90))))
        for k, col in enumerate(("lightred", "light", "lightred")):       # stacked tail lights, clear of the hull
            g.join(P.nav_light(col, .13).moved(chain(T(4.28, Y(1.08), d["z"]+.42-.42*k), rot("x", 90))))
        if detail() < 2:
            for s in POD_ENDS[1:-2] if fine() else ():
                g.join(P.lathe([(d["r"]+.002, -.003), (d["r"]+.002, .003)], pal("#1D1B18", .8), 48).moved(chain(T(d["x"], Y(s), d["z"]), rot("x", -90))))
            for a in range(10 if fine() else 0):
                g.join(P.box(.006, 6.5, .004, pal("#1D1B18", .8)).moved(chain(T(d["x"], Y(5.1), d["z"]), rot("y", 36*a), T(z=d["r"]))))
            for s in (2.9, 5.4, 7.9):
                g.join(P.lathe([(d["r"]+.002, -.04), (d["r"]+.022, -.03), (d["r"]+.022, .03), (d["r"]+.002, .04)], PALE, 40).moved(chain(T(d["x"], Y(s), d["z"]), rot("x", -90))))
            g.join(K.thrusters().moved(chain(T(d["x"], Y(2.5), d["z"]), rot("y", 72), T(z=d["r"]))))
            g.join(P.box(.5, 2.6, .16, PALE, .04).at(3.2, Y(6), d["z"]+d["r"]*.95))
        out.join(put(g))
        ship.engine(f"engine_small_tail_{nm}", (side*4.9, Y(2.5), -.43), (side, 0, .3), .1, "small")
        ship.lamp(f"light_tail_{nm}", (side*4.28, Y(.8), d["z"]), "#FF3A26", .8, 5, "nav")

        # fins, leaning out
        can = chain(T(side*1.95, 0, 2.05), rot("y", side*12), T(z=-2.05))
        te = [(1.55, 1.75), (1.25, 2.6), (.75, 4.4), (.62, 5.2)]
        le = [(.80, 5.52), (1.15, 5.66), (1.7, 5.55), (2.3, 5.12), (3.2, 4.25), (4.3, 3.4), (5.6, 2.75), (7.4, 2.15), (7.4, 1.75)]
        cut = .95                                                          # rudder chord
        foot = 2.32                                                        # the rudder ends here; a fixed piece closes the gap down to the hull
        edge = lambda z: float(np.interp(z, [1.75, 2.6], [te[0][0], te[1][0]]))
        body = [te[0], (edge(foot), foot), (edge(foot)+cut, foot), (te[1][0]+cut, 2.6), (te[2][0]+cut*.72, 4.4), (te[2][0]+cut*.62, 4.85)]+[(te[3][0], 4.88), te[3]]+le
        rud = [te[0], te[1], te[2], (.66, 4.84), (te[2][0]+cut*.62-.02, 4.81), (te[2][0]+cut*.72-.02, 4.4), (te[1][0]+cut-.02, 2.6), (edge(foot+.03)+cut-.02, foot+.03)]
        rud = [(edge(foot+.03), foot+.03)]+rud[1:]
        def plate(o, hw, org=(0, 0, 0)):
            reg_o, reg_i = art["fins"][0 if side > 0 else 1], art["fins"][2]
            g = Mesh()
            k = len(o)
            tw = lambda z: hw*float(np.interp(z, [2, 5.6], [1, .45]))
            a = [(tw(z), Y(s), z) for s, z in o]+[(-tw(z), Y(s), z) for s, z in o]
            u = lambda r: [r.uv(s, z) for s, z in o]
            ear = _ears(o)
            ro, ri = (reg_o, reg_i) if side > 0 else (reg_i, reg_o)
            for t in ear:
                g.f.append((tuple(t), "paint", False, [u(ro)[i] for i in t]))
                g.f.append((tuple(k+i for i in t[::-1]), "paint", False, [u(ri)[i] for i in t[::-1]]))
            for i in range(k):
                j = (i+1) % k
                g.f.append(((i, k+i, k+j, j), "tilegrey", False, None))
            g.v = a
            K.cut(g, "paint:"+DGREEN, ((0, 0, 1), 3.85), ((0, 0, -1), -4.4))
            if fine():
                gap = pal("#1D1B18", .8)
                for sx in (1, -1):
                    def lay(q, mat, up=.003):
                        base = [(sx*(tw(z)+up), Y(s), z) for s, z in q.v]
                        g.join(Mesh().add(base, [f[0] if sx > 0 else f[0][::-1] for f in q.f], mat))
                    for z in FIN_ROWS[1:-1]:
                        for s in np.arange(.5, 7.4, .2):
                            if _inside(s-.05, z, o) and _inside(s+.25, z, o):
                                lay(quad(s, s+.2, z-.003, z+.003), gap)
                    for s in FIN_ENDS[1:-1]:
                        for z in np.arange(1.9, 5.6, .2):
                            if _inside(s, z-.05, o) and _inside(s, z+.25, o):
                                lay(quad(s-.003, s+.003, z, z+.2), gap)
                    if hw > .12 and sx == side:                            # number on the outer side
                        t = Mesh()
                        t.v, t.f = [(sx*x+2.95, y+3.18) for x, y, _ in K.letters("117", .33, "x").v], [(f[0][::sx], *f[1:]) for f in K.letters("117", .33, "x").f]
                        lay(t, pal("#2A2927", .5), .004)
            return g.moved(chain(T(*[-c for c in org]), can))
        out.join(plate(body, .13))
        lp = [(s, z) for s, z in [te[3]]+le[:-1]]
        n = (30, 12, 5)[detail()]
        a = np.array(lp); dd = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]; t = np.linspace(0, dd[-1], n)
        ss, zz = np.interp(t, dd, a[:, 0]), np.interp(t, dd, a[:, 1])
        out.join(sweep([(0, Y(s), z) for s, z in zip(ss, zz)], [float(np.interp(z, [2, 5.6], [.19, .10])) for z in zz], "tilegrey").moved(can))
        hinge0, hinge1 = (can @ np.array([0, Y(te[1][0]+cut), 2.6, 1]))[:3], (can @ np.array([0, Y(te[2][0]+cut*.72), 4.4, 1]))[:3]
        r = ship.part(f"rudder_{nm}", tuple(hinge0))
        r.join(plate(rud, .10, tuple(hinge0)))
        ship.moves(r, f"rudder_{nm}", turn=25, axis=tuple(hinge1-hinge0))
        r.join(P.rod((0, 0, 0), tuple(hinge1-hinge0), .085, "tilegrey", 12))      # its hinge tube closes the slot
        if fine():
            for z in (2.75, 3.45, 4.2):
                s = np.interp(z, [2.6, 4.4], [te[1][0]+cut, te[2][0]+cut*.72])
                out.join(P.box(.32, .28, .07, DARK, .02).at(0, Y(s), z).moved(can))
        tipp = (can @ np.array([0, Y(1.2), 5.72, 1]))[:3]
        out.join(P.nav_light("lightamber", .05).at(*tipp))
        ship.lamp(f"light_fin_{nm}", tuple(tipp+[0, 0, .1]), "#FFA23A", .5, 5, "nav")


def quad(s0, s1, z0, z1):
    m = Mesh()
    m.v, m.f = [(s0, z0), (s1, z0), (s1, z1), (s0, z1)], [((0, 1, 2, 3), "", False, None)]
    return m


def _ears(o):
    """Triangles of a simple (s, z) outline, wound to face +X."""
    from mathutils.geometry import tessellate_polygon
    out = []
    for t in tessellate_polygon([[Vector((s, z, 0)) for s, z in o]]):
        a, b, c = (o[i] for i in t)
        out.append(tuple(t) if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]) > 0 else tuple(t)[::-1])
    return out


# ------------------------------------------------------------------ cab
def cab(ship, art):
    out = ship.outside
    mir = lambda r: [(s, x) for s, x in r]+[(s, -x) for s, x in r[::-1]]
    sill, roof = mir(CAB_SILL), mir(CAB_ROOF)
    S3, R3 = [np.array((x, Y(s), SILL_Z)) for s, x in sill], [np.array((x, Y(s), ROOF_Z-.02)) for s, x in roof]
    c = np.array([0, Y(34), 2.7])
    for i in range(len(S3)-1):                                            # nine panes
        q = [S3[i], S3[i+1], R3[i+1], R3[i]]
        nrm = np.cross(q[1]-q[0], q[2]-q[0])
        if np.dot(nrm, q[0]-c) < 0:
            q = q[::-1]
        out.add(q, [(0, 1, 2, 3)], "glass")
    for i in range(len(S3)):
        out.join(P.box(.10, .10, np.linalg.norm(R3[i]-S3[i])+.04, TRIM, .02).at(z=np.linalg.norm(R3[i]-S3[i])/2).moved(P.between(S3[i], R3[i])))
        if i+1 < len(S3):
            for ring, w in ((S3, .12), (R3, .09)):
                ln = np.linalg.norm(ring[i+1]-ring[i])
                out.join(P.box(w, w*.8, ln+.06, TRIM, .02).at(z=ln/2).moved(P.between(ring[i], ring[i+1])))
    # skirt between the hole in the hull and the sill
    q0 = CAB_HOLE[2]
    keys = [((31.6, q0), sill[0]), ((33.2, q0), sill[1]), ((34.7, q0), sill[2]), ((35.8, q0), sill[3]),
            ((36.3, q0), tuple(np.array(sill[3])*.55+np.array(sill[4])*.45)), ((36.3, HULL.q_at(36.3, 1.55)), sill[4])]
    lows, ups = [], []
    sub = (4, 2, 1)[detail()]
    for (a, sa), (b, sb) in zip(keys, keys[1:]):
        for t in np.arange(sub)/sub:
            lows.append(HULL.point(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, .004))
            s, x = np.array(sa)*(1-t)+np.array(sb)*t
            ups.append((x, Y(s), SILL_Z+.02))
    lows.append(HULL.point(*keys[-1][0], .004)); ups.append((sill[4][1], Y(sill[4][0]), SILL_Z+.02))
    nmid = 2 if detail() < 2 else 1
    for q in np.linspace(HULL.q_at(36.3, 1.55), .5, nmid+1)[1:]:
        t = (q-HULL.q_at(36.3, 1.55))/(.5-HULL.q_at(36.3, 1.55))
        lows.append(HULL.point(36.3, q, .004)); ups.append((sill[4][1]*(1-t), Y(sill[4][0]), SILL_Z+.02))
    lows += [(-x, y, z) for x, y, z in lows[-2::-1]]
    ups += [(-x, y, z) for x, y, z in ups[-2::-1]]
    n = len(lows)
    uv = art["skirt"].uv
    out.add(lows+ups, [(k, k+1, n+k+1, n+k) for k in range(n-1)], "paint", [uv(k/(n-1), 0) for k in range(n)]+[uv(k/(n-1), 1) for k in range(n)], smooth=True)
    # wall behind the cab, from the hull up to the roof
    top_z = lambda x: float(np.interp(abs(x), [2.02, 2.46], [ROOF_Z-.02, SILL_Z]))
    low = [HULL.point(31.6, q) for q in np.linspace(HULL.q_at(31.6, SILL_Z-.05), HULL.q_at(31.6, SILL_Z-.05, True), (41, 21, 9)[detail()])]
    n = len(low)
    out.add([(x*.985, y+.01, z-.03) for x, y, z in low]+[(x*.985, y+.01, max(z-.03, top_z(x*.985))) for x, y, z in low], [(k, n+k, n+k+1, k+1)[::-1] for k in range(n-1)], pal(DGREEN, .45))
    # overhanging roof
    ov = [(s+(.20 if s > 35 else .12 if s > 32 else -.25), x+(.16 if x > 0 else -.16)) for s, x in roof]
    o = [(x, Y(s)) for s, x in ov]
    top_, ru = [(x*.93, (y-Y(33.3))*.95+Y(33.3)) for x, y in o], art["roof"].uv
    a, b, t = [(x, y, ROOF_Z-.03) for x, y in o], [(x, y, ROOF_Z+.07) for x, y in o], [(x, y, ROOF_Z+.15) for x, y in top_]
    n = len(o)
    order = range(n)                                                       # starboard back round the nose to port: counter-clockwise from above
    out.add(a, [tuple(order)[::-1]], "darkmetal")
    out.add(a+b, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in order], pal(DGREEN, .45))
    vv = b+t
    out.add(vv, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in order]+[tuple(range(n, 2*n))], "paint", [ru(y+ORIGIN, x) for x, y, _ in vv])
    # beacon, hatch and wipers
    out.join(P.cyl(.13, .08, DARK, 20).at(0, Y(31.9), ROOF_Z+.13))
    out.join(P.lathe([(.10, 0), (.10, .10), (.06, .15), (0, .16)], "lightamber", 20).at(0, Y(31.9), ROOF_Z+.21))
    ship.lamp("light_beacon", (0, Y(31.9), ROOF_Z+.5), "#FFA23A", .8, 9, "nav")
    if fine():
        out.join(P.ring(P.rounded(.9, .9, .15), P.rounded(.78, .78, .12), 0, .04, TRIM).at(.95, Y(33.0), ROOF_Z+.15))
        out.join(grip(.3, YELLOW, stand=.05).at(.95, Y(33.0), ROOF_Z+.15))
        for x in (-1.1, -.95, -.8):
            out.join(P.rod((x, Y(32.6), ROOF_Z+.12), (x, Y(32.45), ROOF_Z+.62), .012, DARK, 6))
        for i in (4, 5, 3):
            m0, m1 = (S3[i]+S3[min(i+1, 9)])/2, (R3[i]+R3[min(i+1, 9)])/2
            nn = np.cross(S3[i+1]-S3[i], R3[i]-S3[i]); nn = nn/np.linalg.norm(nn)*.05
            nn = nn if np.dot(nn, m0-c) > 0 else -nn
            along = (S3[i+1]-S3[i])/np.linalg.norm(S3[i+1]-S3[i])           # parked along the sill, out of the pilots' view
            ln = np.linalg.norm(S3[i+1]-S3[i])*.40
            base, up = m0-along*ln*.8+nn*1.6, (m1-m0)*.045
            out.join(P.rod(base, base+along*ln+up, .012, BLACK, 6)).join(P.rod(base+along*ln*.35+up*1.2, base+along*ln*1.75+up*1.2, .014, BLACK, 6))
        for q in (Q(31.75, 1.35), Q(31.75, 1.35, True)):                   # side markers, on the hull below the glass
            out.join(P.box(.17, .13, .03, DARK, .01), on_hull(31.75, q, .01)).join(P.box(.11, .07, .035, "light", .01), on_hull(31.75, q, .03))


# ------------------------------------------------------------------ nose
def nose(ship, art):
    piv = HULL.point(NOSE_S, .25)
    p = ship.part("panel_nose", piv)
    off = T(*[-c for c in piv])
    sl = HULL.lines((.18, .45, 1.2)[detail()], (38.75,), NOSE_S+.006, 40)
    ql = HULL.qlines((56, 24, 12)[detail()])
    p.join(HULL.skin(sl, ql, "paint", art["hull"].uv), off)
    p.join(HULL.skin(HULL.lines(.6, (), NOSE_S+.006, 39.3), HULL.qlines(24), WELL, None, out=-.10).flipped(), off)
    ship.moves(p, "dock", turn=-105, axis="z")
    out = ship.outside
    ql = HULL.qlines((48, 24, 12)[detail()])
    face = [HULL.point(NOSE_S-.03, q, -.01) for q in ql[:-1]]
    out.add(face, [tuple(range(len(face)))], "darkmetal")                 # bulkhead behind the nose
    v = np.asarray(face)
    if np.cross(v[1]-v[0], v[9]-v[0])[1] < 0:
        out.f[-1] = (out.f[-1][0][::-1], *out.f[-1][1:])
    out.join(HULL.skin([NOSE_S-.03, NOSE_S+.004], ql, K.HOSE, None, out=-.009))  # rubber seal, so no light shows through the joint
    port = chain(T(0, Y(NOSE_S-.03), -.45), rot("x", -90))
    out.join(P.lathe([(.98, 0), (.98, .30), (.90, .38), (.80, .38), (.72, .28), (.72, .05)], PALE, 48), port)
    out.join(P.cyl(.72, .06, "lining", 40), port)
    ship.mark("dock", (0, Y(NOSE_S+.35), -.45))
    if fine():
        for k in range(12):
            t = math.radians(30*k)
            out.join(P.box(.14, .10, .10, STEEL, .015).at(.85, 0, .40), port @ rot("z", 30*k))
        for x, r in ((-.4, .05), (.42, .035), (.5, .03)):
            out.join(P.tube([(x, Y(36.88), -1.3), (x, Y(37.05), -1.3), (x*2, Y(37.05), -1.55)], r, RED if x < 0 else STEEL, 8, .06))
    for z in (.30, -.30, -.90):                                            # hinges: outer knuckles on the hull, middle one on the nose
        q = Q(NOSE_S, z)
        at = lambda x: on_hull(NOSE_S+x, Q(NOSE_S+x, z), .002)
        out.join(K.hinge(at, at(0), reach=-.32))
        if detail() < 2:
            p.join(K.hinge(at, at(0), reach=.32), off)


# ------------------------------------------------------------------ doors that people use
def door_button(ship, door, at, side=1):
    """Lit box hung under the edge of the hull beside a door, at chest height for someone on the ground. side: 1 faces starboard."""
    x, y, z = at
    g = P.box(.26, .11, .42, YELLOW, .014, (0, .055, 0)).join(P.box(.22, .012, .38, DARK, .006, (0, -.002, 0)))
    g.join(P.box(.16, .05, .52, STEEL, .008, (0, .10, .37)))                          # bracket up into the hull
    g.join(P.cyl(.058, .022, STEEL, 24, bevel=.004).turned("x", 90).at(0, -.006, .005))
    g.join(P.cyl(.045, .016, "lightgreen", 24, bevel=.004).turned("x", 90).at(0, -.026, .005))
    g.join(P.box(.24, .10, .018, YELLOW, .005, (0, -.045, .222))).join(P.box(.17, .035, .012, "light", .002, (0, -.045, .209)))
    if fine():
        from .inside_parts import label
        g.join(label(.17, .07, WHITE, text="Door").at(0, -.008, .125))
        for k in (-1, 1):                                       # up and down arrows: it works the stair both ways
            tri = [(-.026, 0), (.026, 0), (0, .036)] if k > 0 else [(-.026, 0), (0, -.036), (.026, 0)]
            g.join(P.slab(tri, 0, .004, WHITE).turned("x", 90).at(.0+k*.045, -.008, -.105))
        g.join(P.box(.19, .004, .035, YELLOW, 0, (0, -.009, -.162)))
        for k in range(5):
            g.join(P.box(.016, .004, .035, BLACK, 0, (-.076+.038*k, -.0105, -.162)))
        for a in (-.095, .095):
            for b in (-.175, .175):
                g.join(P.cyl(.007, .006, STEEL, 6).turned("x", 90).at(a, -.006, b))
        g.join(P.tube([(.05, .06, -.2), (.05, .06, -.25), (.05, .15, -.25), (.05, .15, .60)], .011, BLACK, 8, .04))
    ship.outside.join(g.turned("z", 90*side).at(x, y, z))
    ship.button(door, (x+.03*side, y, z))
    ship.lamp("light_"+door+"_button", (x+.12*side, y, z+.18), "#FFE9C4", .5, 2.2, "cabin")


def side_stair(ship, x0):
    """Boarding stair. Shut, two flights stand folded together inside the airlock on a short carriage. Opening, the carriage
    slides out through the doorway, the upper flight swings down, the lower one unfolds from beneath it, and the rails rise.
    Gives x of the foot. x0: x of the sill."""
    ang, W, n, PLY = 44, .82, 5, .062                          # people can climb 46 degrees at most
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    y0, zh = Y(32.2), LOW+.05                                  # height of the hinge at the sill
    half = (zh-GROUND-.03)/sa/2                                # one flight
    out, gap = .53, .172                                       # carriage travel; between the two flights when folded
    xb = x0-.13-.115                                           # lower flight, next to the door; its rails lie outside it
    xa = xb-gap
    c = ship.part("door_side_carriage", (xa, y0, LOW))
    c.join(P.box(.50, W+.08, .014, "grate", .003, (-.16, 0, .012)))
    for y in (-W/2-.03, W/2+.03):
        c.join(P.box(.16, .02, .11, YELLOW, .006, (-.01, y, .055))).join(P.cyl(.018, .03, STEEL, 10).turned("x", 90).at(0, y, .05))
    ship.moves(c, "door_side", slide=out, axis="x", start=.28, end=.46)
    # docked, the folded stair backs into the airlock, turns and stands along its aft wall, clear of the doorway
    ship.moves(c, "dock_side", slide=1.55-xa, axis="x", start=0, end=.35)
    ship.moves(c, "dock_side", turn=-90, axis="z", start=.25, end=.5)
    ship.moves(c, "dock_side", slide=14.35-y0, axis="y", start=.48, end=.72)
    a = ship.part("door_side_stair_1", (xa, y0, zh), c.name)
    b = ship.part("door_side_stair_2", (xa+gap/2, y0, zh+half), a.name)
    # Modelled folded. `up` is 1 for the upper flight, which stands on its hinge, and -1 for the lower, which hangs from the joint.
    # Once down, the side facing x*-up is the top of the stair.
    def flight(up, dx):
        g = Mesh()
        for y in (-W/2, W/2):
            g.join(P.box(.05, .028, half-.01, BLACK, .006, (dx, y, up*half/2)))
        for k in range(n):
            tread = P.box(.205, W-.03, .028, "grate", .004)
            if fine():
                tread.join(P.box(.03, W-.03, .032, YELLOW, .004, (.09, 0, 0)))      # nosing, so the edge shows
            # level once the stair is down: turned back by what the hinge will add
            g.join(tread.turned("y", -(90+ang) if up > 0 else 90-ang).at(dx, 0, up*(k+.55)*half/n))
        return g
    a.join(flight(1, 0))
    b.join(flight(-1, gap/2))
    ship.moves(a, "door_side", turn=90+ang, axis="y", start=.42, end=.88)
    ship.moves(b, "door_side", turn=-180, axis="y", start=.42, end=.72)    # outwards, away from the upper one, and straight before it could touch the ground
    v, lean = .90*ca, .90*sa                                   # a post that ends upright lies slanted while folded
    for p, up, dx in ((a, 1, 0), (b, -1, gap/2)):
        for y, nm in ((-W/2, "a"), (W/2, "b")):
            t = -up                                            # x direction that is the top once down
            r = ship.part(f"door_side_rail_{nm}{1 if up > 0 else 2}", tuple(np.array(p.pivot)+[dx, y, 0]), p.name)
            s = 1 if y < 0 else -1
            o = t*(.088 if s > 0 else .124)                    # clear of the treads, one rail over the other
            post = lambda u, k=1: (o, s*v*k, up*(u-lean*k))
            r.join(P.tube([(o*.4, 0, up*.72), (o, s*.05, up*(.72-lean*.05/v)), post(.72), post(1.36+.40), post(1.36, .08)], .017, YELLOW, 8, .06))
            r.join(P.rod(post(.72, .5), post(1.36+.2, .5), .013, YELLOW, 8))
            ship.moves(r, "door_side", turn=90*s*up, axis="z", start=.88, end=1)
    ship.solid(((xa-.13+xb+.10)/2, y0, LOW+.75), (xb-xa+.23, W+.06, 1.5), door="door_side")
    # walk on a smooth slope through the middle of the treads, level with the sill at the top
    top = np.array([xa+out+.03, y0, LOW])
    foot_x = top[0]+(LOW-GROUND)/math.tan(math.radians(ang))
    d, nrm, L = np.array([ca, 0, -sa]), np.array([sa, 0, ca]), (LOW-GROUND)/sa+.05
    ship.solid(tuple(top+d*L/2-nrm*.03), (L, W, .06), rot("y", ang), "ramp", "door_side", "open")
    ship.solid(((x0-.2+top[0])/2, y0, LOW-.05), (top[0]-x0+.2, W, .1), kind="ramp", door="door_side", when="open")
    ship.solid((x0-.06, y0, LOW-.05), (.36, 1.0, .1), kind="floor")            # stops short of the slope, or its edge trips people
    return foot_x


def doors(ship, art):
    uv = art["hull"].uv
    # boarding door: swings out and forward, stair unfolds from inside it
    hinge = np.array(HULL.point(SIDE_DOOR[1], (SIDE_DOOR[2]+SIDE_DOOR[3])/2))
    d = ship.part("door_side", tuple(hinge))
    d.join(HULL.patch(*SIDE_DOOR, "paint", uv, thick=.07, step=.12, edge=K.HOSE), T(*-hinge))
    if fine():
        d.join(grip(.22, YELLOW, stand=.05), T(*-hinge) @ on_hull(31.85, Q(32, -.95)) @ rot("z", 90))
        d.join(P.window(.26, .26, STEEL, "glass", .03, .05, .035), T(*-hinge) @ on_hull(32.2, Q(32.2, -.45), .01))
    ship.moves(d, "door_side", turn=155, axis="z", start=0, end=.42)      # far enough to leave the stair room
    ship.moves(d, "dock_side", slide=-.42, axis="x", start=.66, end=.80)    # straight in first: her side leans, and the foot of the door would cut into the frame
    ship.moves(d, "dock_side", slide=.015, axis="z", start=.64, end=.67)     # and off the sill
    ship.moves(d, "dock_side", turn=-90, axis="z", start=.78, end=1)     # inwards there, once the stair is out of its way
    x0 = HULL.half_width(32.2, LOW)-.02
    ship.door("door_side", (x0, Y(32.2), LOW), (1.0, 2.0), ("airlock", "outside"), True, seconds=3.5)
    ship.solid((x0+.06, Y(32.2), LOW+1), (.12, 1.0, 2.0), door="door_side")
    ship.dock("side", (x0, Y(32.2), LOW), (1, 0, 0), (1.0, 2.0), "door_side", "dock_side", seconds=6)
    foot = side_stair(ship, x0)
    door_button(ship, "door_side", (2.50, Y(33.12), -2.58))
    ship.entry("side_stair", (foot+.8, Y(32.2), GROUND), "door_side")
    ship.outside.join(HULL.jamb(*SIDE_DOOR, .16, YELLOW, step=.12))

    # cargo door: folds down level over the wing root, then two ramp leaves unfold to the ground
    s0, s1, q0, q1 = CARGO_DOOR
    sm = (s0+s1)/2
    hz = LOW
    hinge = np.array([-HULL.half_width(sm, hz), Y(sm), hz])
    d = ship.part("door_cargo", tuple(hinge))
    d.join(HULL.patch(*CARGO_DOOR, "paint", uv, thick=.05, step=.12, inner="grate", edge=K.HOSE), T(*-hinge))
    H = .10-LOW
    d.join(P.box(.05, s1-s0-.1, H-.12, "grate", .01, (.03, 0, H/2)))
    ship.moves(d, "door_cargo", turn=-90, axis="y", start=0, end=.45)
    LEAF, drop = 2.04, 30
    A = ship.part("door_cargo_ramp_1", tuple(hinge+[.10, 0, H-.02]), d.name)
    B = ship.part("door_cargo_ramp_2", tuple(np.array(A.pivot)+[.07, 0, -LEAF]), A.name)
    w = s1-s0-.14
    def leaf(s):
        g = P.box(.055, w, LEAF, "grate", .01, (0, 0, s*LEAF/2))
        for y in (-w/2+.03, w/2-.03):
            g.join(P.box(.062, .05, LEAF, YELLOW, .006, (0, y, s*LEAF/2)))
        for k in range(6 if fine() else 0):
            g.join(P.box(.075, w-.2, .03, DARK, .004, (0, 0, s*(k+.6)*LEAF/6)))
        return g
    A.join(leaf(-1)); B.join(leaf(1))
    ship.moves(A, "door_cargo", turn=-(180+drop), axis="y", start=.4, end=.85)
    ship.moves(B, "door_cargo", turn=180, axis="y", start=.55, end=1)
    ship.door("door_cargo", tuple(hinge), (2.2, H), ("hold", "outside"), True, seconds=6)
    ship.solid((hinge[0]-.05, hinge[1], hz+H/2), (.12, 2.2, H), door="door_cargo")
    ex, ez = hinge[0]-H+.02, hz+.10                                        # end of the level part
    ship.solid(((hinge[0]+ex)/2+.1, hinge[1], hz-.0), (H+.25, w, .10), kind="ramp", door="door_cargo", when="open")
    m = rot("y", -drop)
    n = m[:3, :3] @ np.array([0, 0, 1])
    d_ = np.array([-math.cos(math.radians(drop)), 0, -math.sin(math.radians(drop))])
    c = np.array([ex, hinge[1], ez])+d_*LEAF-n*.04
    ship.solid(tuple(c), (2*LEAF+.1, w, .08), m, "ramp", "door_cargo", "open")
    end = np.array([ex, 0, ez])+d_*2*LEAF
    ship.entry("cargo_ramp", (end[0]-.9, hinge[1], GROUND), "door_cargo")
    door_button(ship, "door_cargo", (-3.28, Y(28.05), bot(3.2, 28.05)-.34), -1)    # under the edge of the wing, ahead of the ramp
    ship.outside.join(HULL.jamb(*CARGO_DOOR, .16, YELLOW, step=.12))


# ------------------------------------------------------------------ nose leg and small things
def nose_gear(ship, bay):
    s0, s1, hx = bay
    ship.outside.join(open_bay(s0, s1, -hx, hx, lambda x, s: HULL.point(s, HULL_Q(s, abs(x)))[2], -1.25))
    piv = (0, Y(NOSE_GEAR_S), -1.75)
    leg = ship.part("gear_leg_nose", piv)
    leg.join(K.leg(-GROUND-1.75, .42, .24, .08, .41, knee=1))
    K.leg_brace(ship, "gear_brace_nose", leg, -GROUND-1.75, .08, (.95, .10))
    leg.join(P.cyl(.09, .10, "light", 16).moved(chain(T(0, .12, -.75), rot("x", -80)))) if detail() < 2 else None
    ship.moves(leg, "gear", turn=-90, axis="x", start=.25, end=.9, rest=1)
    ship.foot("gear_nose", (0, Y(NOSE_GEAR_S), GROUND))
    for sg, nm in ((1, "a"), (-1, "b")):
        h = (sg*hx, Y((s0+s1)/2), HULL.point(35.4, HULL_Q(35.4, hx))[2])
        d = ship.part(f"gear_door_nose_{nm}", h)
        q0, q1 = (0, HULL_Q(35.4, hx)) if sg > 0 else (1-HULL_Q(35.4, hx), 1)
        d.join(HULL.patch(s0, s1, q0, q1, "paint", paint()["hull"].uv, thick=.04, inner=INNER, edge=K.HOSE), T(*[-c for c in h]))
        if detail() < 2:                                                   # pressed frame, seal and arms on the inside
            q = lambda t: q0+(q1-q0)*(t if sg < 0 else 1-t)               # 0 at the hinge, 1 at the middle of the ship
            for t in (.05, .93):
                d.join(rib(s0+.03, s1-.03, q(t-.035), q(t+.035), -.036, -.062, INNER), T(*[-c for c in h]))
            for s in np.linspace(s0+.06, s1-.06, 8):
                d.join(rib(s-.022, s+.022, q(.08), q(.90), -.036, -.060, INNER), T(*[-c for c in h]))
            a = K.door_arms(s1-s0, hx, 4, .055).turned("y", -8)
            a.f = [f for f in a.f if f[1] not in (K.CHROME, DARK)]         # no push rod: it would stand where the leg does
            d.join(a.mirrored() if sg > 0 else a)
        ship.moves(d, "gear", turn=-sg*92, axis="y", start=0, end=.3)


def rib(s0, s1, qa, qb, o0, o1, mat):
    """Bar lying along the inside of the skin, between two depths."""
    q0, q1 = min(qa, qb), max(qa, qb)
    sl, ql = np.linspace(s0, s1, max(2, round((s1-s0)/.5)+1)), np.linspace(q0, q1, max(2, round((q1-q0)*HULL.perimeter(s0)/.12)+1))
    ring = [(s, q0) for s in sl]+[(s1, q) for q in ql[1:]]+[(s, q1) for s in sl[-2::-1]]+[(s0, q) for q in ql[-2:0:-1]]
    n = len(ring)
    m = HULL.skin(list(sl), list(ql), mat, None, out=o1).flipped()
    return m.add([HULL.point(*p, o) for o in (o0, o1) for p in ring], [(n+k, n+(k+1) % n, (k+1) % n, k) for k in range(n)], mat)


def HULL_Q(s, x):
    """q on the starboard belly where the hull is x from the middle."""
    for q in np.linspace(0, .25, 600):
        if HULL.point(s, q)[0] >= x:
            return round(float(q), 5)


def markings(ship, sl, ql, holes):
    """Lettering, stripes, panel gaps and service hatches as thin shapes on the skin, so they stay sharp at arm's length."""
    out, ink, paper, red, gold = ship.outside, pal("#2A2927", .5), pal(OFFWHITE, .5), pal("#9A2F22", .5), pal("#B8923A", .5)
    cargo = next(p for p in ship.parts if p.name == "door_cargo")                 # its lettering goes down with it

    def say(text, s, z, port, high, mat, door=None):
        m = K.on_skin(K.letters(text, high, mat), HULL, s, Q(s, z, port), port)
        door.join(m, T(*-np.array(door.pivot))) if door else out.join(m)
    if detail() == 2:
        return
    say("DRAY & SONS", 26.45, .95, False, .235, paper)
    say("DRAY & SONS", 21.0, .95, True, .235, paper)
    for port, s in ((False, 15.6), (True, 18.6)):
        if not fits.under(s, Q(s, -.05, port)):
            say("117", s, -.05, port, .43, ink)
        say("117", 36.6, .10, port, .17, paper)
    say("CARGO 24", 26, -.45, True, .15, ink, cargo)
    if not fine():
        return
    # panel gaps, 6 mm wide, on the lines the picture is painted to
    ends, rows = panel_lines()
    gap, per = pal("#1D1B18", .8), HULL.perimeter(18)
    def blocked(s, q):
        return any(a-.02 < s < b+.02 and c-.002 < q < d+.002 for a, b, c, d in holes) or fits.under(s, q)
    def strip(s0, s1, q0, q1, mat=gap, up=.0016):
        if not blocked((s0+s1)/2, (q0+q1)/2):
            out.join(HULL.skin([s0, s1], [q0, q1], mat, None, out=up))
    clean = [q for q in ql if .13 < q < .87]
    for s in ends[1:-3]:
        for a, b in zip(clean, clean[1:]):
            if HULL.point(s, (a+b)/2)[2] > belly_z(s)+.03:
                strip(s-.003, s+.003, a, b)
    for q in rows:
        for a, b in zip(sl, sl[1:]):
            if HULL.point((a+b)/2, q)[2] > belly_z((a+b)/2)+.03:
                strip(a, b, q-.003/per, q+.003/per)
    def lay(a, b, c, d, mat, up):
        sn, qn = np.linspace(a, b, max(2, round((b-a)/.4)+1)), np.linspace(c, d, max(2, round((d-c)*per/.2)+1))
        out.join(HULL.skin(list(sn), list(qn), mat, None, out=up))
    for a, w in STEPS:                                                     # where feet may go on the roof
        if fits.NOW == "cargo" and 11 < a+w/2 < 17:
            continue
        for q in (.405, .595):
            lay(a, a+w, q-.0045, q+.0045, ink, .003)
            lay(a+.04, a+w-.04, q-.0022, q+.0022, gold, .0045)
    for a, b, c, d, col in PATCHES:                                        # newer plates, riveted over the skin
        if fits.under((a+b)/2, (c+d)/2):
            continue
        lay(a, b, c, d, pal(col, .55), .003)
        for x in np.arange(a+.05, b, .15):
            for q in (c+.03/per, d-.03/per):
                out.join(P.cyl(.007, .0025, STEEL, 6), on_hull(float(x), q, .003))
    # yellow outline and name of the boarding door
    s0, s1, q0, q1 = SIDE_DOOR
    e, w = .055, .016
    p = HULL.perimeter(32.2)
    for a, b, c, d in ((s0-e-w, s1+e+w, q1+e/p, q1+(e+w)/p), (s0-e-w, s0-e, q0, q1+e/p), (s1+e, s1+e+w, q0, q1+e/p)):
        ln, sn = (np.linspace(u, v, max(2, round((v-u)*k/.12)+1)) for u, v, k in ((c, d, p), (a, b, 1)))
        out.join(HULL.skin(list(sn), list(ln), gold, None, out=.003))
    out.join(K.on_skin(K.letters("EXIT", .075, paper), HULL, 32.2, q1+(e+w+.075)/p))
    say("KEEP CLEAR OF RAMP", 26, -1.86, True, .075, red, cargo)
    # service hatches
    rng = np.random.default_rng(117)
    names = ["VENT", "EARTH", "FUEL FILL", "NO STEP", "LIFT HERE", "TEST", "WATER", "OXYGEN"]
    kept = []
    for _ in range(400):
        s, port, z = rng.uniform(3, 35.5), rng.random() < .5, float(rng.choice([-1.45, -1.0, -.55, .40, 1.62, 2.3]))
        if len(kept) == (16 if fits.NOW else 30):
            break
        w, h = rng.uniform(.16, .34), rng.uniform(.12, .24)
        if (31 < s < 36.8 and z > .9 or 24 < s < 33.2 and z < .7 or s > 34.6 or 14 < s < 20 and -.4 < z < .3 or z < belly_z(s)+.3
                or any(abs(s-a) < .9 and abs(z-b) < .5 and port == c for a, b, c in kept)
                or z > 2 and any(a-.4 < s < b+.4 for a, b, *_ in PATCHES)
                or min(abs(s-e) for e in ends) < w*.6 or any(blocked(s+a*(w/2+.1), Q(s, z+b*(h/2+.1), port)) for a in (-1, 0, 1) for b in (-1, 0, 1))):
            continue
        kept.append((s, z, port))
        g = P.ring(P.rounded(w+.010, h+.010, .025), P.rounded(w, h, .02), 0, .0005, gap)
        g.f = g.f[::4]                                                     # the face that shows
        for x in (-1, 1):
            for y in (-1, 1):
                g.join(P.cyl(.008, .0015, STEEL, 8).at(x*(w/2-.022), y*(h/2-.022), 0))
        g.join(K.letters(names[int(rng.integers(len(names)))], .022, red).at(0, -h/2-.032))
        out.join(K.on_skin(g, HULL, s, Q(s, z, port), port, .002))


def dressing(ship):
    out = ship.outside
    # dome over the galley and bunks
    g = P.lathe([(1.02, 0), (1.0, .06), (.90, .10)], PALE, 40).join(P.lathe([(.88*math.cos(t), .08+.42*math.sin(t)) for t in np.linspace(0, math.pi/2, (9, 5, 3)[detail()])], pal(DGREEN, .3), 40))
    out.join(g.moved(chain(T(0, Y(24.4), 2.92), np.diag([1, 1.35, 1, 1]))))
    if detail() == 2:
        return
    for side in (1, -1):
        for z in (.42, -1.02):                                             # thruster blocks either side of the band
            q = Q(35.5, z, side < 0)
            out.join(K.thrusters(), on_hull(35.45, q, .004))
            p = HULL.point(35.45, q)
            ship.engine(f"engine_small_nose_{'r' if side > 0 else 'l'}{'t' if z > 0 else 'b'}", p, (side, 0, .1), .08, "small")
    for s, q in ((30.9, .5), (4.0, .5)):
        out.join(K.thrusters(1, 3), on_hull(s, q, .004))
        ship.engine(f"engine_small_top_{int(s)}", HULL.point(s, q), (0, 0, 1), .08, "small")
    for s in (32.6, 4.6):
        out.join(K.thrusters(1, 3), on_hull(s, 0.0, .004))
        ship.engine(f"engine_small_belly_{int(s)}", HULL.point(s, 0), (0, 0, -1), .08, "small")
    for wins in (WINDOWS, WINDOWS_PORT):                                   # frames and glass
        for a, b, c, d in wins:
            out.join(HULL.jamb(a, b, c, d, .056, STEEL))
            out.join(HULL.skin([a, b], [c, d], "glass", None, out=-.05))
            pts = [HULL.point(*p, .012) for p in ((a, c), (b, c), (b, d), (a, d))]
            for i in range(4):
                e, f = np.array(pts[i]), np.array(pts[(i+1) % 4])
                out.join(P.box(.055, .055, np.linalg.norm(f-e)+.05, TRIM, .012).at(z=np.linalg.norm(f-e)/2).moved(P.between(e, f)))
    # landing lamps in the belly
    for side in (1, -1):
        p = (side*1.35, Y(31.2), HULL.point(31.2, HULL_Q(31.2, 1.35))[2])
        out.join(P.cyl(.14, .05, DARK, 20).at(p[0], p[1], p[2]-.035)).join(P.cyl(.11, .012, "light", 20).at(p[0], p[1], p[2]-.045))
        ship.lamp(f"light_landing_{'right' if side > 0 else 'left'}", (p[0], p[1], p[2]-.1), "#F4F6FF", 5, 60, "landing", spot=(side*.1, .55, -1))
    if not fine():
        return
    for s, x in ((8.4, 0), (16.2, 0)):                                     # blade aerials
        if fits.under(s, .5):
            continue
        out.join(P.slab([(0, 0), (.42, 0), (.25, .45), (.10, .45)], -.02, .02, PALE).moved(chain(T(x, Y(s), 2.95), np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))))
    for s in (20.1, 21.7, 23.3, 6.5, 12.0):                                # grab rails along the roof
        for q in (.462, .538):
            if not fits.under(s, q):
                out.join(grip(.7, STEEL, stand=.07), on_hull(s, q))
    for s, q, w, h in ((13.4, .5, 1.1, .8), (27.4, .465, .7, .5), (10.4, .30, .5, .35), (22.0, .19, .8, .45), (19.6, .81, .6, .5), (29.6, .24, .5, .45), (6.2, .36, .6, .4)):
        if fits.under(s, q):
            continue
        out.join(P.ring(P.rounded(w, h, .06), P.rounded(w-.06, h-.06, .04), -.02, .014, TRIM), on_hull(s, q))
        out.join(P.box(.14, .03, .03, YELLOW, .006, (0, h/2-.09, .02)), on_hull(s, q))
    for s, z in ((33.3, -1.2), (34.4, -.55), (29.5, -.9)):
        for port in (False, True):
            out.join(grip(.32, YELLOW, stand=.06), on_hull(s, Q(s, z, port)))
    for port in (False, True):                                             # vent dots near the belly, fuel points
        if fits.under(18, Q(18, -1.55, port)):
            continue
        for k in range(6):
            out.join(P.cyl(.035, .012, DARK, 10), on_hull(24.9+k*.33, Q(26, -1.55)) if not port else on_hull(17+k*.33, Q(18, -1.55, True)))
        for s in (12.4, 13.0):
            out.join(P.lathe([(.13, 0), (.13, .03), (.10, .035), (.10, .015), (0, .015)], STEEL, 20), on_hull(s, Q(s, -.7, port)))
    for port in (False, True):                                             # air data probes, tubes facing forward
        m = K.probe()
        out.join(m.moved(np.diag([1.0, -1, 1, 1])) if port else m, on_hull(36.6, Q(36.6, -1.12, port)))


TURRET_S, TURRET_HOLE = 19.0, (17.38, 19.62, .60)                          # s of the pivot; s0, s1 and half width cut in the roof


def turret(ship, n=1, s=None):
    """The copilot's gun, turret 1 in data/systems/tern.ron. It lies flat in the roof with its barrel aft, and rises to turn."""
    roof, rise, tilt = 3.0, .36, .10
    s = s or TURRET_S
    s0, s1, w = TURRET_HOLE[0]+s-TURRET_S, TURRET_HOLE[1]+s-TURRET_S, TURRET_HOLE[2]
    me = f"turret_{n}"
    arc = lambda r, a, b, n: [(r*math.cos(t), r*math.sin(t)) for t in np.radians(np.linspace(a, b, n if fine() else n//3))]
    # recess, and the doubler plate round it
    out = ship.outside
    out.join(drop_faces(well(s-.56, s+.56, -.56, .56, roof-.43, roof), (0, 0, -1)))
    out.join(drop_faces(well(s-1.55, s-.50, -.11, .11, roof-.24, roof), (0, 0, -1)))
    key = [(x, s+y) for x, y in arc(.54, -78, 258, 36)]+[(-.11, s-1.55), (.11, s-1.55)]
    edge = [(x, y+(s0+s1)/2) for x, y in P.rounded(2*w+.12, s1-s0+.12, .12)]
    lid = roof+.014
    out.join(sheet(edge, [key], lambda x, y: lid, TRIM, None, True, .5))
    for loop, way in ((edge, 1), (key, -1)):                               # sides of the plate
        n = len(loop)
        v = [(x, Y(y), z) for z in (roof-.06, lid) for x, y in loop]
        out.join(Mesh().add(v, [(i, (i+1) % n, n+(i+1) % n, n+i)[::way] for i in range(n)], TRIM))
    if fine():
        for sg in (1, -1):
            for y in np.array([-1.45, -1.0, -.55, 0, .5])+s:
                out.join(P.cyl(.016, .006, STEEL, 8).at(sg*.615, Y(y), lid))
            out.join(P.box(.03, .74, .004, YELLOW).at(sg*.17, Y(s-1.08), lid+.002))   # keep clear of the barrel

    at = (0, Y(s), roof)
    base = ship.part(me, at)
    base.join(P.cyl(.53, .06, DARK, 40).at(z=-.42))                        # closes the recess when up
    ship.moves(base, me, slide=rise, axis="z")
    turn = ship.part(me+"_turn", at, base.name)
    for sg in (0, 180):
        half = P.slab(arc(.50, -74, 74, 24), -.36, -.03, PALE).join(P.slab(arc(.47, -73, 73, 24), -.03, 0, pal(DGREEN, .4)))
        if fine():
            half.join(P.box(.02, .30, .22, DARK, .004, (.127, .02, -.13)))   # trunnion plate
            half.join(P.box(.13, .22, .012, PALE, .004, (.27, .03, .002)))   # hatch on the lid
            half.join(P.cyl(.055, .02, STEEL, 16).moved(chain(T(.49, 0, -.17), rot("y", 90))))
        turn.join(half.turned("z", sg))
    turn.join(P.box(.17, .06, .13, DARK, .012, (.27, -.435, -.13))).join(P.box(.12, .012, .08, "glass", 0, (.27, -.467, -.13)))   # sight
    gun = ship.part(me+"_gun", (0, at[1], roof-tilt), turn.name)
    gun.join(P.box(.21, .64, .17, GREY, .02, (0, -.08, 0)))
    gun.join(P.box(.13, .42, .12, PALE, .02, (0, -.60, 0)))
    gun.join(P.rod((0, -.78, 0), (0, -1.40, 0), .030, DARK, 14))
    if detail() < 2:
        gun.join(P.rod((0, -1.27, 0), (0, -1.45, 0), .048, STEEL, 14))
    if fine():
        for y in (-1.31, -1.36, -1.41):                                    # muzzle brake
            gun.join(P.box(.102, .018, .03, BLACK, 0, (0, y, 0)))
        for sg in (1, -1):
            gun.join(P.rod((sg*.045, -.38, -.055), (sg*.045, -1.02, -.055), .013, STEEL, 8))
        gun.join(P.box(.11, .03, .09, DARK, .006, (0, -1.03, -.02))).join(P.box(.10, .16, .01, YELLOW, .003, (0, -.60, .061)))
    ship.turret(me, turn, gun, muzzle=1.45, rest=(0, -1, 0), low=-7, high=90)


def add(ship):
    art = paint()
    ship.atlas = art["atlas"]
    if not HULL.cuts:
        colour_hull(HULL)
    qg = HULL_Q(35.4, .48)
    bay = (33.95, 36.8, .48)
    holes = [SIDE_DOOR, CARGO_DOOR, CAB_HOLE, *WINDOWS, *WINDOWS_PORT, (bay[0], bay[1], 0, qg), (bay[0], bay[1], 1-qg, 1)]
    roof = [q for q in np.linspace(.4, .5, 2001) if HULL.point(19, q)[0] <= TURRET_HOLE[2]][0]
    guns = {"medical": [], "escort": [TURRET_S, fits.TURRET_2]}.get(fits.NOW, [TURRET_S])
    holes += [(TURRET_HOLE[0]+t-TURRET_S, TURRET_HOLE[1]+t-TURRET_S, roof, 1-roof) for t in guns]+fits.hull_holes()
    if detail() == 2:                                                      # far away: only what changes the outline
        holes = [CAB_HOLE]
    sl = HULL.lines((.42, 1.1, 3.0)[detail()], [36.3]+[e for h in holes for e in h[:2]], 1.3, NOSE_S-.006)
    ql = HULL.qlines((72, 32, 14)[detail()], [e for h in holes for e in h[2:]])
    ship.outside.join(HULL.skin(sl, ql, "paint", art["hull"].uv, holes))
    tail(ship, art)
    for side in (1, -1):
        wing(ship, art, side)
    cab(ship, art)
    nose(ship, art)
    doors(ship, art)
    nose_gear(ship, bay)
    dressing(ship)
    markings(ship, sl, ql, holes)
    if detail() < 2 and guns:
        turret(ship)
    fits.outside(ship, art, sys.modules[__name__])
    # lumps for bumping into the world
    for k, (a, b) in enumerate(((1.3, 9), (9, 20), (20, 31.6), (31.6, 40))):
        ship.shape(f"hull_{k+1}", [HULL.point(s, q) for s in (a, (a+b)/2, min(b, 39.8)) for q in np.arange(12)/12])
    ship.shape("cab", [(x, Y(s), SILL_Z) for s, x in CAB_SILL]+[(-x, Y(s), SILL_Z) for s, x in CAB_SILL]+[(k*x, Y(s), ROOF_Z+.15) for s, x in CAB_ROOF for k in (1, -1)])
    for sd, nm in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{nm}", [(sd*x, Y(s), z) for x, s in ((2.4, 2.1), (11.5, 2.4), (11.3, 5), (8.2, 10.7), (5.7, 16), (2.6, 16)) for z in (-2.6, -2.0)])
        ship.shape(f"strake_{nm}", [(sd*x, Y(s), z) for x, s in ((2.4, 16), (5.7, 16), (4.25, 24), (3.15, 29), (2.5, 31.5)) for z in (-2.6, -2.2)])
        ship.shape(f"pod_{nm}", [(sd*(3.6+1.25*math.cos(t)), Y(s), -.82+1.25*math.sin(t)) for s in (1.05, 9.5) for t in np.arange(8)*math.pi/4]+[(sd*3.6, Y(11.2), -.82)])
        ship.shape(f"fin_{nm}", [(sd*(1.95+(z-2.05)*.21+k), Y(s), z) for s, z in ((1.5, 2), (.6, 5.3), (1.7, 5.6), (7.4, 2.1)) for k in (-.12, .12)])
