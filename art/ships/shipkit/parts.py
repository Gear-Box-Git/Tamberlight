"""Outside fittings made to be looked at from arm's length: wheels, legs, bay doors, thrusters, hinges, lettering.
Like prims, each returns a Mesh around the origin and thins itself out at lower detail."""
import functools
import math
import os
import numpy as np
import bpy  # noqa: F401  (makes mathutils importable)
from .mesh import Mesh, T, rot, chain, fine, detail
from . import prims as P
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from .mats import pal, STEEL, DARK, BLACK, YELLOW, RED, GREY

CHROME, CAST, IVORY = pal("#C9CACB", .14, 1), pal("#77766F", .5, .6), pal("#D8D4CA", .45)
SCORCH, RUBBER, HOSE = pal("#5A4A3C", .45, .7), "rubber", pal("#141413", .75)
FONTS = os.path.join(os.path.dirname(__file__), "..", "fonts")


def bolt(r=.012, h=.008, mat=STEEL, washer=True):
    """Hexagon head on z = 0, on its washer. Its hidden underside is left out."""
    if not washer:
        return P.lathe([(r, 0), (r, h)], mat, 6, cap1=True, smooth=False)
    return P.cyl(r*1.45, h*.3, mat, 10).join(P.cyl(r, h, mat, 6).at(z=h*.3))


def bolts(points, r=.012, h=.008, mat=STEEL, washer=True):
    m = Mesh()
    if fine():
        for x, y, z in points:
            m.join(bolt(r, h, mat, washer).at(x, y, z))
    return m


def round_about(r, n, z=0.0, turn=0.0):
    return [(r*math.cos(t), r*math.sin(t), z) for t in np.linspace(0, 2*math.pi, n, endpoint=False)+math.radians(turn)]


def strap(a, b, wa, wb, thick, mat, across=(1, 0, 0)):
    """Tapered link with a round boss at each end. `across` is the way its pins point."""
    a, b, c = (np.asarray(q, float) for q in (a, b, across))
    z = (b-a)/np.linalg.norm(b-a)
    y = np.cross(z, c)
    y /= np.linalg.norm(y)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = z, y, np.cross(z, y), a
    ln = float(np.linalg.norm(b-a))
    g = P.slab([(0, -wa/2), (ln, -wb/2), (ln, wb/2), (0, wa/2)], -thick/2, thick/2, mat)
    for x, w in ((0, wa), (ln, wb)):
        g.join(P.cyl(w*.62, thick*1.5, mat, 16, bevel=thick*.15).at(x, 0, -thick*.75))
        g.join(P.cyl(w*.25, thick*1.9, STEEL, 10).at(x, 0, -thick*.95))
    return g.moved(m)


# ---------------------------------------------------------------- wheels and legs
def wheel(r=.45, w=.32, hub=IVORY, outer=0):
    """Tyre on a bolted hub, axle along X. The rim closes the tyre's hole.
    outer: the side people see, +1 or -1. The other side is left plain. 0 dresses both."""
    rr = r*.60
    side = [(rr, .40), (rr*1.05, .47), (r*.80, .50), (r*.90, .475), (r*.965, .40), (r*.99, .31)]
    tread = []
    for z in ((.20, .065) if fine() else ()):                             # four grooves
        g, d = .017, r*.022
        tread += [(r, z+g), (r-d, z+g*.6), (r-d, z-g*.6), (r, z-g)]
    top = side+tread
    pr = [(a, -z*w) for a, z in top]+[(a, z*w) for a, z in top[::-1]]
    m = P.lathe(pr, RUBBER, 56)
    dish = [(rr*1.07, .455), (rr*1.07, .485), (rr*1.0, .485), (rr*.95, .42), (rr*.88, .25), (rr*.52, .20), (rr*.48, .27),
            (rr*.34, .30), (rr*.31, .37), (rr*.27, .40), (0, .40)]
    face = P.lathe([(a, z*w) for a, z in dish], hub, 40)
    plain = P.lathe([(a, z*w) for a, z in dish], hub, 28)
    if fine():
        for x, y, _ in round_about(rr*.70, 8):                            # cooling holes with a pressed lip
            z = w*.240
            face.join(P.cyl(rr*.095, .003, BLACK, 14).at(x, y, z))
            face.join(P.lathe([(rr*.135, -.004), (rr*.125, .006), (rr*.10, .006), (rr*.095, 0)], hub, 14).at(x, y, z))
        face.join(bolts(round_about(rr*.41, 8, w*.285, 22), rr*.040, .012))
        face.join(bolts(round_about(rr*.915, 16, w*.335), rr*.022, .012, washer=False))
        face.join(P.cyl(rr*.16, .012, STEEL, 6).at(z=w*.40))
        face.join(P.cyl(.007, .04, STEEL, 6).at(rr*.80, 0, w*.23))        # valve
        face.join(P.box(r*.075, .022, .004, RED).at(rr*1.22, 0, w*.499))  # creep mark: shows if the tyre slips on the rim
    m.join(plain if outer < 0 else face).join((plain if outer > 0 else face).moved(np.diag([1.0, 1, -1, 1])))
    return m.turned("y", 90)


def leg(length, r=.45, w=.32, strut=.10, track=.6, knee=1, wheels=2):
    """Leg hanging from its pivot at the origin; wheel bottoms at z = -length. knee: side (+1 or -1 in Y) of the torque links."""
    if detail() == 2:
        return P.gear_leg(length, wheels, r, w, strut, track)
    ax, body = -length+r, length*.50
    m = P.lathe([(strut*1.05, -body-.05), (strut*1.45, -body-.045), (strut*1.45, -body+.03), (strut*1.28, -body+.045), (strut*1.28, -body*.60),
                 (strut*1.42, -body*.57), (strut*1.42, -body*.50), (strut*1.28, -body*.47), (strut*1.28, -.10), (strut*1.7, -.04), (strut*1.7, .06), (0, .07)], IVORY, 28)
    m.join(P.lathe([(0, -body-.05), (strut*1.05, -body-.05)], DARK, 28))
    m.join(P.lathe([(strut*1.10, -body-.075), (strut*1.18, -body-.07), (strut*1.18, -body-.045)], pal("#8C6A33", .4, .8), 28))   # bronze gland
    m.join(P.cyl(strut*.86, abs(ax)-body, CHROME, 28).at(z=ax))
    m.join(P.rod((-strut*2.9, 0, 0), (strut*2.9, 0, 0), strut*.95, CAST, 20))                                                     # trunnion
    for s in (-1, 1):
        m.join(P.box(.05, strut*2.7, strut*2.7, CAST, .012, (s*strut*2.3, 0, 0)))
    # axle
    m.join(P.box(strut*2.3, strut*2.5, strut*2.4, CAST, .02, (0, 0, ax)))
    m.join(P.cyl(strut*1.12, strut*1.1, CAST, 24, bevel=.01).at(z=ax+strut*1.0))
    m.join(P.rod((-track/2, 0, ax), (track/2, 0, ax), strut*.72, CAST, 18))
    for x in ([0] if wheels == 1 else [-track/2, track/2]):
        m.join(wheel(r, w, outer=int(np.sign(x))), T(x, 0, ax))
        if detail() < 2 and wheels > 1:                                   # brake pack between wheel and leg
            s = math.copysign(1, x)
            m.join(P.rod((x-s*w*.60, 0, ax), (x-s*w*.38, 0, ax), r*.40, DARK, 24))
            m.join(P.box(w*.22, r*.30, r*.26, CAST, .012, (x-s*w*.60, 0, ax+r*.34))) if fine() else None
    # torque links
    y0, k = knee*strut*1.35, knee*(strut*1.3+length*.115)
    top, low = -body+.01, ax+strut*1.5
    mid = (top+low)/2
    for s in (-1, 1):
        x = s*strut*.62
        m.join(strap((x, y0, top), (x*.55, k, mid), strut*.75, strut*.45, .022, IVORY))
        m.join(strap((x, y0, low), (x*.55, k, mid), strut*.75, strut*.45, .022, IVORY))
    m.join(P.rod((-strut*.85, k, mid), (strut*.85, k, mid), strut*.16, STEEL, 10))
    m.join(P.box(strut*1.5, strut*.7, strut*.8, CAST, .01, (0, knee*strut*1.25, top)))
    if fine():
        for s in (-1, 1):                                                 # brake hoses: down the leg, slack past the piston, to the brakes
            x = s*strut*1.36
            y = -knee*strut*.55
            m.join(P.tube([(x, y, -.05), (x, y, -body+.02), (x*1.3, y*2.6, (ax-body)/2), (x*1.2, y*1.6, ax+strut*1.4), (s*(track/2-w*.60), y*.5, ax+r*.40)], .011, HOSE, 8, .12))
            for z in (-body*.25, -body*.72):
                m.join(P.box(.034, .034, .022, STEEL, .004, (x, y, z)))
        m.join(P.box(strut*1.2, .004, strut*1.5, YELLOW, .001, (0, -knee*strut*1.43, -body*.535)))      # placard
        m.join(P.box(strut*1.0, .005, strut*.5, BLACK, .001, (0, -knee*strut*1.43, -body*.525)))
        m.join(bolts(round_about(strut*1.31, 10, -body-.046), .008, .010).moved(chain(T(0, 0, -2*body-.09), rot("x", 180))))
        ring = P.lathe([(.034+.009*math.cos(t), .009*math.sin(t)) for t in np.linspace(0, 2*math.pi, 9)], RED, 16)
        m.join(ring.turned("y", 90).at(0, -knee*(strut*1.25+.035), ax))   # tow ring
        for x in (-1, 1):
            m.join(bolt(strut*.35, .02).turned("y", 90*x).at(x*strut*2.95, 0, 0))
    return m


# ---------------------------------------------------------------- bay doors
def leg_brace(ship, name, leg, length, strut, to):
    """Brace and jack from halfway down a leg to `to`, (y, z) from its pivot, where they meet the bay.
    They fold down along the leg as it goes up. As part of the leg they would swing through the roof of the bay."""
    a, b = np.array([0, math.copysign(strut*1.3, to[0]), -length*.265]), np.array([0, to[0], to[1]])
    part = ship.part(name, tuple(np.asarray(leg.pivot)+a), parent=leg.name)
    fold = 90+math.degrees(math.atan2(b[2]-a[2], abs(b[1]-a[1])))
    ship.moves(part, "gear", turn=math.copysign(fold, to[0]), axis="x", start=.25, end=.9, rest=1)
    if not fine():                                                         # too thin to see from afar
        return
    b, a = b-a, a*0
    c = b*.55+np.array([0, 0, -.045])
    for s in (-1, 1):
        part.join(strap(a+[s*strut*.7, 0, 0], c+[s*strut*.45, 0, 0], .075, .06, .02, IVORY))
    part.join(strap(c, b, .075, .07, .035, IVORY))
    part.join(P.rod(c-[strut*.8, 0, 0], c+[strut*.8, 0, 0], .018, STEEL, 10))
    o = np.array([strut*1.5, 0, 0])                                        # retraction jack beside it
    e = b*.50+[0, 0, .10]
    part.join(P.rod(a+o+[0, 0, .10], e+o, .018, CHROME, 12)).join(P.rod(e+o, b+o+[0, 0, .04], .034, DARK, 14))


def door_arms(length, reach, n=3, thick=.05, mat=IVORY):
    """Gooseneck hinges and a push rod for a bay door. The hinge line is Y at the origin, the door reaches to +X with its inside facing +Z."""
    m = Mesh()
    if detail() == 2:
        return m
    ys = np.linspace(-length/2+.16, length/2-.16, n)
    for y in ys:
        arm = [(reach*.52, thick), (.06, thick), (.015, thick+.035), (-.035, thick+.01), (-.05, thick+.045), (-.005, thick+.095), (.05, thick+.075), (reach*.34, thick+.030), (reach*.52, thick+.022)]
        v = [(x, y+e, z) for e in (-.014, .014) for x, z in arm]
        k = len(arm)
        g = Mesh()
        for t in tessellate_polygon([[Vector((a, b, 0)) for a, b in arm]]):
            p = [arm[i] for i in t]
            ccw = (p[1][0]-p[0][0])*(p[2][1]-p[0][1])-(p[1][1]-p[0][1])*(p[2][0]-p[0][0]) > 0
            t = tuple(t) if ccw else tuple(t)[::-1]
            g.f += [(t, mat, False, None), (tuple(k+i for i in t[::-1]), mat, False, None)]
        area = sum(arm[i][0]*arm[(i+1) % k][1]-arm[(i+1) % k][0]*arm[i][1] for i in range(k))
        for i in range(k):
            j = (i+1) % k
            q = (i, k+i, k+j, j)
            g.f.append((q if area > 0 else q[::-1], mat, False, None))
        g.v = v
        m.join(g)
        m.join(P.rod((-.02, y-.035, thick+.055), (-.02, y+.035, thick+.055), .014, STEEL, 10))
        m.join(P.box(reach*.40, .085, .008, mat, .002, (reach*.34, y, thick+.004)))
        m.join(bolts([(reach*u, y+e, thick+.008) for u in (.20, .34, .48) for e in (-.028, .028)], .008, .007))
    y = (ys[0]+ys[1])/2
    a, b = np.array([reach*.62, y, thick+.035]), np.array([reach*.10, y, thick+.52])
    m.join(P.box(.09, .06, .05, CAST, .008, (a[0], y, thick+.022)))
    m.join(P.rod(a, a+(b-a)*.55, .014, CHROME, 12)).join(P.rod(a+(b-a)*.5, b, .026, DARK, 14))
    return m


def flat_door(reach, length, outer, inner, thick=.055):
    """Bay door: hinge line on Y at the origin, skin on z = 0 facing down, reaching to +X. Pressed frame, seal and arms inside."""
    e = .014 if fine() else 0
    m = Mesh()
    skin = P.slab([(e, -length/2+e), (reach-e, -length/2+e), (reach-e, length/2-e), (e, length/2-e)], 0, .012, outer)
    m.join(skin)
    m.join(P.box(reach, length, thick-.022, inner, .006, (reach/2, 0, .010+(thick-.022)/2)))
    top = thick-.012
    if detail() < 2:                                                      # raised frame and ribs on the inside
        bar, h = .045, .022
        for x in (bar/2+.012, reach-bar/2-.012):
            m.join(P.box(bar, length-.024, h, inner, .006, (x, 0, top+h/2-.004)))
        n = max(2, round(length/.42))
        for y in np.linspace(-length/2+bar/2+.012, length/2-bar/2-.012, n+1):
            m.join(P.box(reach-2*bar-.02, bar, h*.96, inner, .006, (reach/2, y, top+h/2-.004)))
    if fine():
        for x, y, lx, ly in ((reach/2, -length/2, reach, .014), (reach/2, length/2, reach, .014), (reach, 0, .014, length)):
            m.join(P.box(lx, ly, .016, HOSE, .004, (x, y, thick*.62)))    # rubber seal
        m.join(bolts([(x, y, top+.017) for x in (.035, reach-.035) for y in np.linspace(-length/2+.12, length/2-.12, max(3, round(length/.21)))], .007, .005, washer=False))
    return m.join(door_arms(length, reach, 3, thick))


# ---------------------------------------------------------------- thrusters, probe, hinges
def thrusters(cols=2, rows=2, pitch=.2, r=.07, skin=IVORY):
    """Cluster of small rocket nozzles firing along +Z, standing on a bolted fairing."""
    w, h = cols*pitch+.10, rows*pitch+.10
    a, b, c = (P.rounded(w-d, h-d, min(.07, h*.3)-d*.3) for d in (0, .012, .05))
    n = len(a)
    m = Mesh()
    v = [(x, y, -.10) for x, y in a]+[(x, y, .010) for x, y in a]+[(x, y, .016) for x, y in b]+[(x, y, .034) for x, y in c]
    m.add(v, [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(3) for k in range(n)]+[tuple(range(3*n, 4*n))], skin)
    for i in range(cols):
        for j in range(rows):
            at = T((i-(cols-1)/2)*pitch, (j-(rows-1)/2)*pitch, .034)
            tall = r*1.05
            m.join(P.lathe([(r*1.34, 0), (r*1.34, .006), (r*1.02, .010), (r*.86, tall*.35), (r*.92, tall*.70), (r*1.05, tall), (r*.97, tall+.004)],
                           [STEEL, STEEL, "darkmetal", "darkmetal", SCORCH, SCORCH], 20), at)
            m.join(P.lathe([(r*.97, tall+.004), (r*.80, tall*.66), (r*.56, tall*.32), (r*.34, tall*.10), (0, tall*.08)], ["throat"]*4, 20), at)
            m.join(bolts(round_about(r*1.20, 6, .006, 22), .0055, .005, washer=False), at)
    if fine():
        ux, uy = (w-.026)/2, (h-.026)/2
        rim = [(x, sy*uy, .014) for sy in (-1, 1) for x in np.linspace(-ux+.06, ux-.06, 2+cols)]+[(sx*ux, y, .014) for sx in (-1, 1) for y in np.linspace(-uy+.06, uy-.06, 2+rows)]
        m.join(bolts(rim, .006, .003, washer=False))
    return m


def probe(length=.46):
    """Air data probe: a swept mast on a bolted foot, with a tube pointing along +X. Foot on z = 0."""
    m = P.lathe([(1, -.01), (1, .006), (.86, .012), (0, .012)], IVORY, 28).moved(np.diag([.115, .055, 1, 1]))
    out = [(.055*math.cos(t)*(1.0 if math.cos(t) > 0 else 1.25), .016*math.sin(t)) for t in np.linspace(0, 2*math.pi, 16, endpoint=False)]
    n, up, v = len(out), .15, []
    for k, z in ((1, .008), (.72, up*.6), (.62, up)):
        v += [(x*k+z*.35, y*k, z) for x, y in out]
    m.add(v, [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(2) for k in range(n)], IVORY, smooth=True)
    x0 = up*.35-.075
    m.join(P.lathe([(0, 0), (.010, .008), (.020, .05), (.021, .16), (.015, .22), (.0125, length-.03), (.0095, length-.006), (.0065, length)],
                   [IVORY]*4+[STEEL]*3, 18), chain(T(x0, 0, up+.006), rot("y", 90)))
    m.join(P.cyl(.0065, .001, BLACK, 10), chain(T(x0+length-.0008, 0, up+.006), rot("y", 90)))
    return m.join(bolts([(.075, .022, .011), (.075, -.022, .011), (-.078, .020, .011), (-.078, -.020, .011)], .0065, .005))


def hinge(leaf_at, half, width=.17, reach=.30, mat=IVORY):
    """One half of a big outside hinge, in ship coordinates. The pin runs along Y of the frame `half`, at its origin.
    leaf_at(x) gives the skin frame x metres from the pin along local X; the sign of reach says which way this leaf goes.
    A positive reach carries the middle knuckle, a negative one the outer two and the pin."""
    lift, rad = .046, .030
    sg = math.copysign(1, reach)
    m = Mesh()
    ys = [(0, width*.42)] if reach > 0 else [(-width*.40, width*.32), (width*.40, width*.32)]
    for y, ln in ys:
        m.join(P.cyl(rad, ln, mat, 20, bevel=.004).turned("x", -90).at(0, y-ln/2, lift), half)
        m.join(P.box(.085, ln*.96, .032, mat, .005, (sg*.045, y, .026)), half)
    if reach < 0:
        m.join(P.cyl(.015, width*1.24, STEEL, 12).turned("x", -90).at(0, -width*.62, lift), half)
        for s in (-1, 1):
            m.join(P.cyl(.022, .012, STEEL, 6).turned("x", -90).at(0, s*width*.60-.006, lift), half)
    r = abs(reach)                                                        # strap: wide at the pin, round at its end
    out = [(.015, -width/2), (r*.45, -width*.46)]+[(r-width*.30+width*.30*math.cos(t), width*.30*math.sin(t)) for t in np.linspace(-1.35, 1.35, 9)]+[(r*.45, width*.46), (.015, width/2)]
    mid = r*.55
    g = P.slab([(x-mid, y) for x, y in out], -.012, .013, mat)
    g.join(P.slab([((x-mid)*.86, y*.80) for x, y in out], .012, .020, mat))
    g.join(bolts([(x-mid, y, .019) for x, y in ((r*.30, -width*.26), (r*.30, width*.26), (r*.58, -width*.20), (r*.58, width*.20), (r*.82, 0))], .011, .009))
    return m.join(g if sg > 0 else g.turned("z", 180), leaf_at(sg*mid))


# ---------------------------------------------------------------- lettering
@functools.cache
def _glyphs(text, font, curve=3):
    """Letters as flat triangles, capitals 1 tall, centred on the origin."""
    c = bpy.data.curves.new("letters", "FONT")
    c.body, c.font, c.resolution_u, c.fill_mode = text, bpy.data.fonts.load(os.path.join(FONTS, font), check_existing=True), curve, "FRONT"
    o = bpy.data.objects.new("letters", c)
    me = o.to_mesh()
    v = np.array([q.co[:2] for q in me.vertices])
    f = [tuple(p.vertices) for p in me.polygons]
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    lo, hi = v.min(0), v.max(0)
    return (v-(lo+hi)/2)/(hi[1]-lo[1]), f


def letters(text, high, mat, font="Barlow-Bold.ttf", curve=3):
    """Lettering as real shapes, so it stays sharp at any distance. Flat on z = 0, `high` metres tall. curve: cuts round each bend."""
    v, f = _glyphs(text, font, curve)
    m, a = Mesh(), v*high
    keep = []
    for t in f:
        p = a[list(t[:3])]
        d = p[1]-p[0], p[2]-p[0]
        keep.append(t if d[0][0]*d[1][1]-d[0][1]*d[1][0] > 0 else t[::-1])
    return m.add([(x, y, 0) for x, y in a], keep, mat)


def on_skin(m, hull, s, q, port=False, out=.004):
    """Lay a flat Mesh on a Hull with its origin at (s, q), reading the right way up from outside."""
    k = (-1 if port else 1)
    per = hull.perimeter(s)
    g = Mesh()
    g.f = list(m.f)
    g.v = [tuple(map(float, hull.point(s+k*x, q+k*y/per, out+z))) for x, y, z in m.v]
    return g


# ---------------------------------------------------------------- colour areas on any mesh
def cut(m, mat, *planes, only="paint"):
    """Give part of a mesh another material with a straight clean edge. planes: ((nx, ny, nz), d), inside where n.p > d.
    Texture places are kept, so "paint:#RRGGBB" tints the same picture."""
    out, spots = [], {}
    def corner(p, q, t):
        w = tuple(a+(b-a)*t for a, b in zip(m.v[p[0]], m.v[q[0]]))
        key = tuple(round(c, 6) for c in w)
        if key not in spots:
            spots[key] = len(m.v)
            m.v.append(w)
        return (spots[key], tuple(a+(b-a)*t for a, b in zip(p[1], q[1])) if p[1] else None)
    for ids, old, smooth, uv in m.f:
        poly = list(zip(ids, uv or [None]*len(ids)))
        if old == only:
            for n, d in planes:
                a = [float(np.dot(n, m.v[k]))-d for k, _ in poly]
                a = [0 if abs(x) < 1e-6 else x for x in a]
                if min(a) >= 0:
                    continue
                if max(a) <= 0:
                    break
                ins, outs = [], []
                for i, c in enumerate(poly):
                    j = (i+1) % len(poly)
                    if a[i] >= 0:
                        ins.append(c)
                    if a[i] <= 0:
                        outs.append(c)
                    if a[i]*a[j] < 0:
                        x = corner(c, poly[j], a[i]/(a[i]-a[j]))
                        ins.append(x)
                        outs.append(x)
                out.append((tuple(k for k, _ in outs), old, smooth, [u for _, u in outs] if uv else None))
                poly = ins
            else:
                old = mat
        out.append((tuple(k for k, _ in poly), old, smooth, [u for _, u in poly] if uv else None))
    m.f = out
    return m


# ---------------------------------------------------------------- main engines
def bell(r, length, throat=.32, n=72):
    """Big rocket bell pointing down -Z, mouth at z = 0. Rolled lip, cooling hoops, tube walls inside and an injector at the throat."""
    k = 13 if fine() else 5 if detail() == 1 else 3
    pr = [(r*(throat+(1-throat)*(1-t)**.62), length*t) for t in 1-np.linspace(1, 0, k)**1.25]
    at = lambda z: float(np.interp(z, [q for _, q in pr], [a for a, _ in pr]))
    m = P.lathe(pr, "darkmetal", n)
    m.join(P.lathe([(q*.972, z+.002) for q, z in pr], "throat", n).flipped())
    if detail() == 2:
        return m.join(P.cyl(r*throat, .02, "throat", n).at(z=length))
    lip = [(r*.985+.022*math.cos(t), .012+.022*math.sin(t)) for t in np.linspace(-math.pi, math.pi, 9 if fine() else 5)]
    m.join(P.lathe(lip, SCORCH, n))
    for t in np.linspace(.12, .74, 6):                                     # hoops outside
        z, w = length*t, length*.012
        m.join(P.lathe([(at(z-w)-.004, z-w), (at(z)+w*1.5, z-w*.6), (at(z)+w*1.5, z+w*.6), (at(z+w)-.004, z+w)], STEEL, 48))
    if fine():
        for t in (.30, .62):                                               # joints inside
            z = length*t
            m.join(P.lathe([(at(z)*.972, z-.012), (at(z)*.955, z-.006), (at(z)*.955, z+.006), (at(z)*.972, z+.014)], "throat", n).flipped())
        for a in range(6):                                                 # coolant pipes up the outside
            path = [(at(length*t)+out, 0, length*t) for t, out in ((.05, .012), (.09, .045), (.30, .045), (.52, .045), (.76, .045), (.93, .045), (.97, .012))]
            m.join(P.tube(path, .020, CAST, 8).turned("z", 60*a+15))      # both ends meet the bell
    m.join(P.lathe([(0, length), (r*throat*.99, length)], "throat", 36).flipped())
    if fine():                                                             # injector face
        for q, c in ((.30, 6), (.58, 12), (.82, 18)):
            for x, y, _ in round_about(r*throat*q, c):
                m.join(P.cyl(.012, .012, CAST, 6).at(x, y, length-.014))
    return m.join(P.cyl(r*throat*1.5, length*.28, "darkmetal", 28, r2=r*throat*1.1).at(z=length+.004))
