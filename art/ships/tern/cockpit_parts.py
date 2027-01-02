"""Small things for the Tern's cockpit: switches, gauges, seats, mugs, lettering.

Panel pieces lie on the XY plane with Y up and Z towards the person; `face` puts them on a real surface.
"""
import functools
import math
import os
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.print import size as paper_size, printed
from shipkit.mats import BLACK, DARK, RED, STEEL, YELLOW, pal

CREAM, SHELL = pal("#B9B5A7", .6), pal("#98958A", .62)
PANEL, PANEL2 = pal("#3C4042", .62), pal("#2E3133", .66)          # dark instrument faces
FRAME, EDGE = pal("#9B9B90", .55), pal("#6F7069", .6)
RUSSET, STITCH = pal("#74402A", .6), pal("#A08C66", .9)
WEB, PAPER, INK = pal("#7A6A4B", .95), pal("#DAD5C6", .85), pal("#CFCBBE", .7)
FOLDER, SOFT = pal("#1F4A38", .7), pal("#1F2021", .8)
DIAL, WORN = pal("#131516", .5), pal("#8C8A82", .4, .7)


def face(origin, normal, up=(0, 0, 1)):
    """Transform from panel space to the world."""
    z = np.asarray(normal, float)
    z = z/np.linalg.norm(z)
    y = np.asarray(up, float)-z*np.dot(up, z)
    y /= np.linalg.norm(y)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, origin
    return m


def toward(m, verts, mat, see, smooth=False):
    """Add one polygon that is seen from the point `see`."""
    v = np.asarray(verts, float)
    n = np.zeros(3)
    for k in range(len(v)):
        n += np.cross(v[k], v[(k+1) % len(v)])
    ids = list(range(len(v)))
    if np.dot(n, np.asarray(see)-v.mean(0)) < 0:
        ids.reverse()
    m.add(v, [ids], mat, smooth=smooth)
    return m


def plate(w, h, mat, x=0, y=0, z=.0012):
    """Flat painted patch or line on a panel."""
    return Mesh().add([(x-w/2, y-h/2, z), (x+w/2, y-h/2, z), (x+w/2, y+h/2, z), (x-w/2, y+h/2, z)], [(0, 1, 2, 3)], mat)


def outline(w, h, mat=INK, t=.0016, z=.0012):
    m = plate(w, t, mat, 0, h/2, z).join(plate(w, t, mat, 0, -h/2, z))
    return m.join(plate(t, h, mat, w/2, 0, z)).join(plate(t, h, mat, -w/2, 0, z))


@functools.cache
def _glyphs(text):
    import bpy
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "BarlowCondensed-SemiBold.ttf")
    c = bpy.data.curves.new("label", "FONT")
    c.font, c.body, c.size, c.resolution_u = bpy.data.fonts.load(os.path.abspath(path), check_existing=True), text, 1, 1
    c.align_x, c.align_y = "CENTER", "CENTER"
    ob = bpy.data.objects.new("label", c)
    me = ob.to_mesh()
    v, f = [tuple(p.co) for p in me.vertices], [tuple(p.vertices) for p in me.polygons]
    up = sum(p.normal.z*p.area for p in me.polygons)
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    return v, [q if up > 0 else q[::-1] for q in f]


def label(text, h=.012, mat=INK, x=0, y=0, z=.0014):
    """Printed lettering, h is about the cap height."""
    if not fine():
        return None
    v, f = _glyphs(text)
    k = h/.7
    return Mesh().add([(a*k+x, b*k+y, z) for a, b, _ in v], f, mat)


def rivet(r=.006, mat=FRAME):
    a = [(r*math.cos(t), r*math.sin(t)) for t in np.linspace(0, 2*math.pi, 5, endpoint=False)]
    return Mesh().add([(x, y, 0) for x, y in a]+[(0, 0, r*.6)], [(k, (k+1) % 5, 5) for k in range(5)], mat, smooth=True)    # there are over a thousand


def rivets(a, b, normal, pitch=.07, r=.006, mat=FRAME, ends=.5):
    """Row of rivet heads from a to b."""
    m = Mesh()
    if not fine():
        return m
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(1, round(np.linalg.norm(b-a)/pitch))
    one = rivet(r, mat)
    for k in range(n):
        m.join(one, face(a+(b-a)*(k+ends)/n, normal, (0, 0, 1) if abs(normal[2]) < .9 else (0, 1, 0)))
    return m


def pillow(sx, sy, sz, mat, e=.38, n=18, k=9, wear=0.0, seed=1):
    """Stuffed cushion: a box gone soft."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28, 6)
    p = lambda c, q: math.copysign(abs(c)**q, c)
    v = []
    for i in range(1, k):
        a = -math.pi/2+math.pi*i/k
        for j in range(n):
            b = 2*math.pi*j/n
            d = 1+wear*(math.sin(3*b+ph[0])*math.cos(2*a+ph[1])+.6*math.sin(5*b+ph[2]+a*3))
            v.append((sx/2*p(math.cos(a), e)*p(math.cos(b), e)*d, sy/2*p(math.cos(a), e)*p(math.sin(b), e)*d, sz/2*p(math.sin(a), e)*d))
    f = [(i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j) for i in range(k-2) for j in range(n)]
    lo, hi = len(v), len(v)+1
    v += [(0, 0, -sz/2), (0, 0, sz/2)]
    f += [(lo, (j+1) % n, j) for j in range(n)]+[(hi, (k-2)*n+j, (k-2)*n+(j+1) % n) for j in range(n)]
    return Mesh().add(v, f, mat, smooth=True)


def sweep(path, profile, mat, smooth=False, wobble=None, closed=False):
    """Run a (forward, z) profile along an (x, y) path with mitred corners. Profile going down on the near side faces aft."""
    p = np.asarray(path, float)
    d = np.diff(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    nn = np.c_[-d[:, 1], d[:, 0]]
    v, k = [], len(profile)
    for i in range(len(p)):
        a, b = nn[max(i-1, 0)], nn[min(i, len(nn)-1)]
        m = (a+b)/np.linalg.norm(a+b)
        m = m/max(.5, np.dot(m, a))
        w = wobble(i) if wobble else 0
        v += [(p[i][0]+m[0]*(f+w), p[i][1]+m[1]*(f+w), z+w*.4) for f, z in profile]
    f = []
    for i in range(len(p)-1):
        for j in range(k if closed else k-1):
            j1 = (j+1) % k
            f.append((i*k+j1, (i+1)*k+j1, (i+1)*k+j, i*k+j))
    m = Mesh().add(v, f, mat, smooth=smooth)
    if closed:
        e = (len(p)-1)*k
        m.f += [(tuple(range(k)), mat, False, None), (tuple(range(e, e+k))[::-1], mat, False, None)]
    return m


# ---------------------------------------------------------------- panel pieces
def toggle(on=False, mat=STEEL, h=.024):
    """Bat switch, up when on."""
    m = P.cyl(.0062, .004, DARK, 6)
    return m.join(P.cyl(.0024, h, mat, 5, r2=.0042).turned("x", -28 if on else 28).at(0, 0, .002))


def guard(mat=RED, open_=False):
    """Red flip cover over a switch."""
    m = P.box(.02, .034, .016, mat, .003, (0, 0, .009))
    if open_:
        m = m.at(0, -.017, 0).turned("x", 80).at(0, .017, .004).join(toggle(True))
    return m.join(P.box(.024, .005, .008, DARK, 0, (0, .019, .004)))


def button(mat=SOFT, w=.02, h=.013):
    return P.box(w+.004, h+.004, .003, DARK, 0, (0, 0, .0015)).join(P.box(w, h, .007, mat, .0015, (0, 0, .0035)))


def pip(mat, r=.0045):
    """Small round indicator lamp."""
    return P.cyl(r*1.5, .003, DARK, 8).join(P.lathe([(r, .003), (r*.6, .006), (0, .007)], mat, 8))


def knob(r=.013, h=.016, mat=SOFT):
    m = P.lathe([(r*1.15, 0), (r, .003), (r*.86, h-.002), (r*.7, h)], mat, 12, cap1=True)
    return m.join(plate(r*.16, r*.8, INK, 0, r*.4, h+.0006))


def gauge(r=.034, needle=40, arc=None, ticks=9):
    """Round dial with a needle."""
    m = P.lathe([(r*1.16, 0), (r*1.14, .008), (r*1.02, .011), (r*.98, .004)], DARK, 20)
    m.join(P.lathe([(r*.99, .0041), (0, .0041)], DIAL, 20))
    for k in range(ticks):
        a = math.radians(225-270*k/(ticks-1))
        c = arc if arc and k >= ticks-2 else INK
        m.join(plate(r*.05, r*.17, c, 0, r*.82, .005).turned("z", math.degrees(a)-90))
    m.join(plate(r*.36, r*.05, INK, 0, -r*.42, .005))
    m.join(Mesh().add([(-r*.045, -r*.15, .0065), (r*.045, -r*.15, .0065), (0, r*.72, .0065)], [(0, 1, 2)], pal("#E3D9BF", .6)).turned("z", needle))
    return m.join(P.cyl(r*.09, .008, DARK, 6))


def scuffs(w, h, n, seed=1, mats=None):
    """Thin handling marks, thicker towards the bottom and the sides."""
    m = Mesh()
    if not fine():
        return m
    rng = np.random.default_rng(seed)
    mats = mats or (pal("#8B887C", .7), pal("#B3B0A3", .55), pal("#7C786D", .7))
    for k in range(n):
        x, y = (rng.beta(.45, .45)-.5)*w, (rng.beta(.6, 1.1)-.5)*h
        a, l, t = rng.uniform(0, math.pi), rng.uniform(.008, .045), rng.uniform(.0008, .0035)
        dx, dy = l*math.cos(a), l*math.sin(a)
        px, py = -t*math.sin(a), t*math.cos(a)
        z = .0003+.00002*k
        m.add([(x-dx, y-dy, z), (x+px*-1, y-py, z), (x+dx, y+dy, z), (x+px, y+py, z)], [(0, 1, 2, 3)], mats[k % len(mats)])
    return m


def screws(w, h, r=.004):
    m = Mesh()
    for x in (-1, 1):
        for y in (-1, 1):
            m.join(rivet(r, WORN), T(x*w/2, y*h/2, .0005))
    return m


def subpanel(w, h, mat=PANEL2, thick=.006, title=None):
    """Raised instrument plate with corner screws."""
    m = P.box(w, h, thick, mat, .002, (0, 0, thick/2)).join(screws(w-.018, h-.018).at(z=thick))
    return m.join(label(title, .008, INK, 0, h/2-.011, thick+.001)) if title else m


def tag(text, h=.009, mat=PANEL2, ink=INK):
    """Engraved plate with a word on it."""
    v, _ = _glyphs(text) if fine() else ([(0, 0, 0), (1, 0, 0)], 0)
    w = (max(p[0] for p in v)-min(p[0] for p in v))*h/.7+h*1.3
    m = P.box(w, h*1.9, .002, mat, 0, (0, 0, .001))
    return m.join(label(text, h, ink, 0, 0, .0028))


# ---------------------------------------------------------------- loose things
def mug(mat, r=.04, h=.095):
    m = P.lathe([(r*.86, 0), (r*.96, .006), (r, h-.004), (r*.97, h), (r*.88, h-.002), (r*.86, h*.80)], mat, 20, cap0=True)
    m.join(P.lathe([(r*.87, h*.80), (0, h*.80)], pal("#23160E", .25), 20))
    return m.join(P.tube([(r*.95, 0, h*.8), (r*1.65, 0, h*.76), (r*1.65, 0, h*.3), (r*.92, 0, h*.22)], .0062, mat, 6, .02))


def cup_ring(r=.05):
    return P.lathe([(r*1.2, 0), (r*1.2, .014), (r*1.04, .016), (r*1.0, .006)], SOFT, 20).join(P.lathe([(r, .0062), (0, .0062)], SOFT, 20))


def sheets(name, n=3, seed=2):
    """Loose papers lying on z = 0, sheet `name` of art/print on top."""
    rng = np.random.default_rng(seed)
    w, h = paper_size("tern", name)
    m = printed("tern", name, hold="lying", curl=.004).turned("x", -90)
    for k in range(n-1):
        m = m.at(0, 0, .0017).join(P.box(w, h, .0016, PAPER).turned("z", rng.uniform(-7, 7)).at(rng.uniform(-.008, .008), rng.uniform(-.008, .008), .001))
    return m


def clipboard(name):
    w, h = paper_size("tern", name)
    m = P.box(w+.02, h+.03, .005, pal("#5B4632", .7), .002, (0, 0, .0025)).join(sheets(name, 2, 5).at(0, -.006, .005))
    m.join(P.box(w*.45, .022, .010, DARK, .003, (0, h/2, .013)))
    pen = P.cyl(.0036, .13, YELLOW, 6).join(P.cyl(.0036, .014, pal("#C9A77C", .8), 6, r2=.0008).at(z=.13)).join(P.cyl(.0038, .012, RUSSET, 6).at(z=-.012))
    return m.join(pen.turned("y", 90).turned("z", 4).at(-.055, -h/2-.002, .0115))


def cooler(h=.15, r=.058):
    """Little cabin air mover on a stalk, facing -Y (aft)."""
    m = P.cyl(.028, .012, SOFT, 14, bevel=.003).join(P.rod((0, 0, .01), (0, 0, h-r*.6), .0045, DARK, 6))
    g = Mesh()
    for k, q in enumerate((r, r*.72, r*.44, r*.2)):
        z = .018+.012*(1-(q/r)**2)
        ring = [(q*math.cos(a), q*math.sin(a), z) for a in np.linspace(0, 2*math.pi, 21)]
        g.join(P.tube(ring, .0013, DARK, 4))
    for a in range(0, 360, 45):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        g.join(P.tube([(r*c, r*s, -.012), (r*c, r*s, .018), (r*.44*c, r*.44*s, .0275), (r*.15*c, r*.15*s, .029)], .0012, DARK, 3))
    g.join(P.tube([(r*math.cos(a), r*math.sin(a), -.012) for a in np.linspace(0, 2*math.pi, 21)], .0016, DARK, 4))
    for a in (20, 110, 200, 290):
        b = P.box(r*.62, r*.36, .0016, SOFT).turned("x", 28).at(r*.45, 0, .004)
        g.join(b.turned("z", a))
    g.join(P.cyl(.012, .038, SOFT, 10).at(z=-.03))
    return m.join(g, face((0, 0, h), (0, -1, .12)))


def handset():
    """Radio handset, long side up Y, back on z = 0."""
    m = pillow(.045, .17, .034, SOFT, .5, 14, 7).at(z=.032)
    for y in (-.066, .066):
        m.join(P.cyl(.024, .022, SOFT, 14, bevel=.004).at(0, y, .004))
    return m


def coil(a, b, r=.011, turns=16, wire=.0024, sag=.05):
    """Curly cord that hangs between two points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    pts = []
    for t in np.linspace(0, 1, turns*6+1):
        c = a+(b-a)*t-np.array([0, 0, sag*4*t*(1-t)])
        w = 2*math.pi*turns*t
        pts.append(c+np.array([r*math.cos(w), r*math.sin(w), 0]))
    return P.tube(pts, wire, SOFT, 4)


# ---------------------------------------------------------------- seats
def strap(points, w, mat=WEB, t=.004, normal=(0, 1, 0)):
    """Flat webbing through points; normal is the way its face looks."""
    p = [np.asarray(q, float) for q in points]
    n = np.asarray(normal, float)
    v = []
    for i, c in enumerate(p):
        d = p[min(i+1, len(p)-1)]-p[max(i-1, 0)]
        s = np.cross(n, d)
        s /= np.linalg.norm(s)
        u = np.cross(d, s)
        u /= np.linalg.norm(u)
        v += [c-s*w/2-u*t/2, c+s*w/2-u*t/2, c+s*w/2+u*t/2, c-s*w/2+u*t/2]
    f = []
    for i in range(len(p)-1):
        for j in range(4):
            f.append((i*4+j, i*4+(j+1) % 4, i*4+4+(j+1) % 4, i*4+4+j))
    m = Mesh().add(v, f, mat)
    e = len(v)-4
    m.f += [((3, 2, 1, 0), mat, False, None), ((e, e+1, e+2, e+3), mat, False, None)]
    return m


def buckle(s=.045):
    return P.box(s, s*1.05, .012, DARK, .003, (0, 0, .006)).join(P.box(s*.6, s*.5, .006, STEEL, .002, (0, 0, .013)))


def pilot_seat(seed=1):
    """Worn seat facing +Y, floor under the hip point at the origin; hip at z = 0.52."""
    m = Mesh()
    # runners and pedestal
    for s in (-1, 1):
        m.join(P.box(.05, .74, .03, "darkmetal", .006, (s*.17, .02, .015)))
        m.join(P.box(.03, .7, .012, STEEL, 0, (s*.17, .02, .036)))
        m.join(P.box(.075, .12, .04, DARK, .008, (s*.17, .2, .055))).join(P.box(.075, .12, .04, DARK, .008, (s*.17, -.18, .055)))
        m.join(P.rod((s*.17, .2, .06), (s*.17, -.1, .36), .016, "darkmetal")).join(P.rod((s*.17, -.18, .06), (s*.17, .12, .36), .016, "darkmetal"))
    m.join(P.rod((-.17, .01, .25), (.17, .01, .25), .013, "darkmetal"))
    m.join(P.box(.46, .46, .05, SHELL, .012, (0, .01, .375)))
    m.join(P.tube([(.1, .20, .36), (.1, .24, .32), (.1, .33, .32), (.2, .34, .32)], .008, DARK, 6, .02)).join(P.cyl(.013, .05, RUSSET, 8).turned("y", 90).at(.18, .34, .32))
    # cushion
    m.join(pillow(.50, .53, .135, "cloth", .34, 28, 10, .006, seed).at(0, .025, .455))
    m.join(pillow(.485, .15, .115, "cloth", .5, 22, 9, .01, seed+4).at(0, .235, .462))
    for s in (-1, 1):
        m.join(pillow(.075, .46, .12, "cloth", .45, 16, 8, .01, seed+s+2).at(s*.225, .01, .485))
    # back: shell, tube, cushion, all leaning 9 degrees
    b = Mesh()
    H, W = .80, .50
    out = P.rounded(W, H, .11, 5)
    up = face((0, 0, H/2), (0, -1, 0))                         # panel facing aft
    b.join(P.slab(out, -.018, .018, pal("#A3A093", .62), SHELL), up)
    b.join(scuffs(.40, .72, 46, seed), chain(up, T(0, 0, .0182)))
    pts = [(x, y, 0) for x, y in P.rounded(W+.03, H+.03, .12, 4)]
    b.join(P.tube(pts+[pts[0]], .0145, "darkmetal", 8), up)
    pts = [(x, y, -.03) for x, y in P.rounded(W+.012, H+.012, .115, 4)]
    b.join(P.tube(pts+[pts[0]], .008, RUSSET, 6), up)
    if fine():
        edge = P.rounded(W-.045, H-.045, .09, 3)
        for k in range(len(edge)):
            a, c = np.array(edge[k]), np.array(edge[(k+1) % len(edge)])
            n = max(1, round(np.linalg.norm(c-a)/.075))
            for j in range(n):
                q = a+(c-a)*j/n
                b.join(rivet(.0065, SHELL), chain(up, T(q[0], q[1], .018)))
    b.join(pillow(.46, .13, .76, "cloth", .36, 28, 12, .006, seed+7).at(0, .065, .40))
    b.join(pillow(.34, .06, .22, "cloth", .5, 18, 8, .01, seed+8).at(0, .135, .17))
    for s in (-1, 1):
        b.join(pillow(.085, .16, .60, "cloth", .45, 16, 10, .01, seed+s+9).at(s*.205, .085, .36))
    # map pocket with folders, on the back
    pk = Mesh()
    pk.join(P.box(.17, .25, .004, PAPER).turned("z", 5).at(-.055, .115, .012)).join(P.box(.17, .25, .004, pal("#E6E0CF", .85)).turned("z", -4).at(.02, .10, .018))
    pk.join(P.box(.19, .22, .006, FOLDER, .001).turned("z", -3).at(-.03, .092, .026)).join(P.box(.14, .22, .006, RUSSET, .001).turned("z", 4).at(.065, .078, .036))
    w0, w1, d0, d1, y0, y1 = .185, .19, .03, .062, -.15, .075      # canvas pouch, open at the top
    nx = 10
    rows = [(y0, .012, .94), (y0+.02, d0, 1), (-.05, d0+.022, 1.0), (.03, d1-.006, 1.01), (y1, d1, 1.02), (y1+.004, d1-.007, 1.02), (y1-.03, d1-.012, 1)]
    v = []
    for y, d, k in rows:
        for i in range(nx+1):
            t = -1+2*i/nx
            bulge = (1-abs(t)**5)
            v.append((t*w0*k, y+.006*math.cos(t*4+seed)*(y > 0), .002+d*bulge*(1+.10*math.sin(t*6+y*20+seed))))
    f = [(r*(nx+1)+i, r*(nx+1)+i+1, (r+1)*(nx+1)+i+1, (r+1)*(nx+1)+i) for r in range(len(rows)-1) for i in range(nx)]
    pk.join(Mesh().add(v, f, "canvas", smooth=True))
    top = [v[4*(nx+1)+i] for i in range(nx+1)]
    pk.join(P.tube(top, .0055, RUSSET, 5))
    for s in (-1, 1):
        pk.join(plate(.0025, .19, STITCH, s*.172, -.045, .021))
    b.join(pk, chain(up, T(0, -.175, .018)))
    # harness seen from behind: a V into a reel
    for s in (-1, 1):
        b.join(strap([(s*.11, -.030, .74), (s*.075, -.028, .60), (s*.03, -.028, .46)], .042, WEB, .004, (0, -1, 0)))
        b.join(strap([(s*.11, -.030, .74), (s*.10, -.02, .812), (s*.10, .06, .822), (s*.095, .142, .74), (s*.09, .148, .5), (s*.05, .155, .22)], .042, WEB, .004, (0, -1, .01)))
        b.join(P.box(.055, .012, .035, STEEL, .003, (s*.093, .152, .56)))
    b.join(P.box(.075, .03, .06, DARK, .006, (0, -.034, .445))).join(P.box(.05, .006, .035, STEEL, .002, (0, -.051, .445)))
    # headrest
    for s in (-1, 1):
        b.join(P.rod((s*.07, .0, .78), (s*.07, .01, .92), .008, STEEL, 8))
    b.join(pillow(.36, .125, .215, "leather", .42, 28, 12, .010, seed+11).at(0, .02, .955))
    b.join(P.box(.30, .004, .0025, STITCH, 0, (0, -.0435, .955)))
    m.join(b, chain(T(0, -.215, .41), rot("x", 9)))
    # lap belt and buckle on the cushion
    for s in (-1, 1):
        m.join(strap([(s*.245, -.10, .47), (s*.20, -.07, .545), (s*.12, .02, .540), (s*.035, .07, .536)], .042, WEB, .004, (0, .1, 1)))
    m.join(buckle(.05).at(0, .085, .530))
    # arm rests, close in: whoever gets up stands between them and the side console
    for s in (-1, 1):
        m.join(P.rod((s*.265, -.24, .69), (s*.265, .16, .705), .013, "darkmetal")).join(P.cyl(.0165, .04, SOFT, 10).turned("x", -90).at(s*.265, .15, .705))
        m.join(P.rod((s*.24, -.235, .69), (s*.29, -.235, .69), .017, DARK))
        m.join(pillow(.068, .30, .055, "leather", .5, 18, 8, .015, seed+20+s).at(s*.268, -.03, .735))
    return m


def jump_seat():
    """Fold-down seat on a wall at y = 0, facing +Y, floor at z = 0."""
    m = P.box(.44, .03, 1.02, SHELL, .008, (0, .015, .85))
    m.join(pillow(.38, .07, .46, "cloth", .4, 18, 9, .01, 3).at(0, .06, .86)).join(pillow(.28, .07, .15, "leather", .45, 18, 8, .01, 4).at(0, .06, 1.25))
    m.join(P.box(.40, .37, .025, SHELL, .006, (0, .235, .445))).join(pillow(.38, .35, .075, "cloth", .36, 20, 8, .01, 5).at(0, .24, .485))
    for s in (-1, 1):
        m.join(P.rod((s*.205, .36, .44), (s*.205, .03, .22), .010, STEEL)).join(P.box(.02, .04, .08, DARK, .004, (s*.205, .045, .45)))
        m.join(strap([(s*.09, .03, 1.16), (s*.09, .10, 1.10), (s*.10, .105, .75), (s*.12, .13, .54)], .04, WEB, .004, (0, 1, 0)))
        m.join(strap([(s*.19, .06, .50), (s*.14, .2, .53), (s*.03, .27, .528)], .04, WEB, .004, (0, .1, 1)))
    return m.join(buckle().at(0, .28, .525))
