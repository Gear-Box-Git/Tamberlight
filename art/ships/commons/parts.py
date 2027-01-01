"""Painted walls with holes, windows and roofs for the Commons."""
import math
import zlib
import numpy as np
from shipkit import Mesh, T, detail, fine
from shipkit.mats import DARK, STEEL, YELLOW, pal
from stray import patchwork as W
from stray.patchwork import P
from stray.patchwork import cells


def pwall(sh, name, o, u, v, L, H, holes=()):
    """Plated wall from corner o along u and v, seen from the u x v side. holes: (u0, u1, v0, v1)."""
    donor, cell = sh.kind[name]
    r = sh.base
    RW, RH = r.a[1], r.b[1]
    o, u, v = (np.asarray(q, float) for q in (o, u, v))
    n = np.cross(u, v)
    m = Mesh()
    sd = zlib.crc32(repr([round(float(c), 1)+0.0 for c in (*o, L, H)]).encode())
    k = (1, 2, 2)[detail()] if sh.far or detail() else 1
    if detail() == 2:
        cell = (max(cell[0], L/2), max(cell[1], H/2))
    weld = fine() and not sh.far
    at = lambda x, y, q=0: o+u*x+v*y+n*q

    def clear(lo, hi, c, d, cuts):
        """What is left of lo to hi on the strip c to d once the holes are out."""
        t = lo
        for e, f in sorted((max(lo, h[0]), min(hi, h[1])) for h in cuts if h[2] < (c+d)/2 < h[3] and h[1] > lo and h[0] < hi)+[(hi, hi)]:
            if e-t > 1e-4:
                yield t, e
            t = max(t, f)
    for i, (a0, a1, rows) in enumerate(cells(L, H, (cell[0]*k, cell[1]*k), donor, sd)):
        for j, (b0, b1, c) in enumerate(rows):
            w, h = min(a1-a0, RW), min(b1-b0, RH)
            p, q = ((sd+i*37+j*101) % 97)/97*(RW-w), ((sd+i*53+j*17) % 89)/89*(RH-h)
            near = [e for e in holes if e[0] < a1 and e[1] > a0 and e[2] < b1 and e[3] > b0]
            cut = sorted({b0, b1, *(min(b1, max(b0, y)) for e in near for y in e[2:])})
            for y0, y1 in zip(cut, cut[1:]):
                for x0, x1 in clear(a0, a1, y0, y1, near) if y1-y0 > 1e-4 else ():
                    uv = [r.uv(p+(x-a0)/(a1-a0)*w, q+(y-b0)/(b1-b0)*h) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
                    m.add([at(x0, y0), at(x1, y0), at(x1, y1), at(x0, y1)], [(0, 1, 2, 3)], "paint:"+c, uv)
            if weld and j:
                for x0, x1 in clear(a0, a1, b0, b0, holes):
                    m.join(W.bead([(at(x, b0+.024, -.002), at(x, b0, .009), at(x, b0-.024, -.002)) for x in (x0, x1)]))
        if weld and i:
            turned = [(e[2], e[3], e[0], e[1]) for e in holes]
            for y0, y1 in clear(0, H, a0, a0, turned):
                m.join(W.bead([(at(a0-.024, y, -.002), at(a0, y, .009), at(a0+.024, y, -.002)) for y in (y0, y1)]))
    return m


def wall_x(sh, name, x, sg, y0, y1, z0, z1, holes=()):
    """Wall on the plane x, seen from the sg side. holes in y and z."""
    if sg > 0:
        return pwall(sh, name, (x, y0, z0), (0, 1, 0), (0, 0, 1), y1-y0, z1-z0, [(a-y0, b-y0, c-z0, d-z0) for a, b, c, d in holes])
    return pwall(sh, name, (x, y1, z0), (0, -1, 0), (0, 0, 1), y1-y0, z1-z0, [(y1-b, y1-a, c-z0, d-z0) for a, b, c, d in holes])


def wall_y(sh, name, y, sg, x0, x1, z0, z1, holes=()):
    if sg < 0:
        return pwall(sh, name, (x0, y, z0), (1, 0, 0), (0, 0, 1), x1-x0, z1-z0, [(a-x0, b-x0, c-z0, d-z0) for a, b, c, d in holes])
    return pwall(sh, name, (x1, y, z0), (-1, 0, 0), (0, 0, 1), x1-x0, z1-z0, [(x1-b, x1-a, c-z0, d-z0) for a, b, c, d in holes])


def flat(sh, name, x0, x1, y0, y1, z):
    """Painted sheet facing up."""
    return pwall(sh, name, (x0, y0, z), (1, 0, 0), (0, 1, 0), x1-x0, y1-y0)


def lit(k):
    """Far-off windows: some lit, some not, always the same ones."""
    return "lightwarm" if (k*7919 % 13) < 6 else pal("#14181A", .15)


def pane(x, y, z, sg, w, h, k=0, frame=STEEL, real=False):
    """Window in a wall on plane x facing sg. real: see through it close up; otherwise a painted-over or lit pane."""
    if detail() == 2:
        s = sg*w/2
        return Mesh().add([(x+sg*.03, y-s, z-h/2), (x+sg*.03, y+s, z-h/2), (x+sg*.03, y+s, z+h/2), (x+sg*.03, y-s, z+h/2)], [(0, 1, 2, 3)], lit(k))
    m = pane_flat(w+.1, h+.1, frame, "glass" if real and fine() else lit(k))
    # stand it upright: its own +Z becomes the outward side, its own +Y becomes up
    t = np.array([[0, 0, sg, x], [sg, 0, 0, y], [0, 1, 0, z], [0, 0, 0, 1.0]])
    return m.moved(t)


def pane_flat(w, h, frame, glass):
    """Square-framed window on XY facing +Z, a bar across a wide one."""
    b, d, o = .07, .13, .025
    m = Mesh().add([(-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0)], [(0, 1, 2, 3)], glass)
    for s in (-1, 1):
        m.join(P.box(b, h+2*b, d, frame, 0, (s*(w/2+b/2), 0, o))).join(P.box(w, b, d, frame, 0, (0, s*(h/2+b/2), o)))
    if fine():
        m.join(P.box(w+2*b+.10, .10, .03, frame, 0, (0, -h/2-b-.01, o+d/2)))
        if w > 1.2:
            m.join(P.box(.04, h, .06, frame, 0, (0, 0, o)))
    return m


def far_port(r, glass):
    """Porthole for places nobody can walk up to, looking along +Z."""
    m = W._spin([(r*1.42, -.03), (r*1.42, .05), (r*1.05, .07), (r, .02)], STEEL, 18)
    return m.add([(r*math.cos(k*math.pi/9), r*math.sin(k*math.pi/9), .02) for k in range(18)], [tuple(range(18))], glass)


def fender(r, w):
    """Tyre with its foot on z = 0, axle along Z."""
    return W._spin([(r*.56, w*.15), (r*.64, 0), (r*.86, 0), (r, w*.22), (r, w*.78), (r*.86, w), (r*.64, w), (r*.56, w*.85), (r*.56, w*.15)], "rubber", 24)


def rungs(h, w=.45, mat=YELLOW, stays=True):
    """Welded ladder up +Z, climbed from -Y, held off by a stay at each end."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.box(.03, .06, h, mat, 0, (s*w/2, 0, h/2)))
        for z in (.4, h-.5) if stays else ():
            m.join(P.box(.03, .16, .04, mat, 0, (s*w/2, .11, z)))
    for z in np.arange(.3, h, .3):
        m.join(P.box(w, .028, .028, mat, 0, (0, 0, z)))
    return m


def thrusters(n, m_, w, h):
    """Plate of small jets facing +Z, n by m_."""
    m = P.box(w, h, .16, pal(W.CREAM, .6), .02, (0, 0, .06))
    for i in range(n):
        for j in range(m_):
            m.join(W._spin([(.07, .10), (.075, .20), (.115, .34), (.095, .34), (.05, .16)], DARK, 12).join(W._disc(.055, .161, "throat", 8)).at(w*((i+.5)/n-.5), h*((j+.5)/m_-.5)))
    return m


def reveal(x0, x1, y, z, w, h, mat=STEEL):
    """The four inside faces of a window hole through a wall from x0 to x1."""
    a, b = min(x0, x1), max(x0, x1)
    m = Mesh()
    c = [(y-w/2, z-h/2), (y+w/2, z-h/2), (y+w/2, z+h/2), (y-w/2, z+h/2)]
    for k in range(4):
        p, q = c[k], c[(k+1) % 4]
        m.add([(a, *p), (a, *q), (b, *q), (b, *p)], [(0, 1, 2, 3)], mat)
    # both windings: it is seen from inside the hole only, so keep the inward one
    n = np.cross(np.subtract(m.v[1], m.v[0]), np.subtract(m.v[3], m.v[0]))
    return m if n[2] > 0 else m.flipped()


def prism(sh, name, outline, y0, y1):
    """Sheets.prism() with its long sides facing outwards: everything but the two ends, which come last."""
    m = sh.prism(name, outline, y0, y1)
    m.f = [(i[::-1], mat, s, u and u[::-1]) for i, mat, s, u in m.f[:-2]]+m.f[-2:]
    return m


def roof(sh, r, out):
    """A shed's lid. No two sheds came from the same yard."""
    x0, x1, z = 4.2, r.depth+.5, r.h+.3
    y0, y1 = r.y0-.45, r.y1+.45
    sg = r.side
    L = y1-y0

    def lay(m):
        out.join(m if sg > 0 else m.mirrored())
    if r.roof == "gable":
        mid = (x0+x1)/2
        lay(prism(sh, r.donor, [(x0, z), (x1, z), (x1, z+.15), (mid, z+2.3), (x0, z+.15)], y0, y1))
        if detail() < 2:
            lay(P.rod((mid, y0-.1, z+2.33), (mid, y1+.1, z+2.33), .09, STEEL, 6))
    elif r.roof == "gable_x":
        n = 2
        for k in range(n):
            a, b = y0+L*k/n, y0+L*(k+1)/n
            m = prism(sh, r.donor if k else r.front, [(a, z), (b, z), (b, z+.1), ((a+b)/2, z+1.9), (a, z+.1)], -x1, -x0)
            lay(m.turned("z", 90))
    elif r.roof == "saw":
        n = 4
        for k in range(n):
            a, b = y0+L*k/n, y0+L*(k+1)/n
            lay(prism(sh, r.donor, [(a, z), (b, z), (b, z+1.9), (a, z+.1)], -x1, -x0).turned("z", 90))
            if detail() < 2:
                w = (x1-x0-.8)/4
                for j in range(4):
                    c = x0+.4+w*(j+.5)
                    lay(pane_flat(w-.1, 1.3, YELLOW, lit(k*5+j)).moved(np.array([[-1, 0, 0, c], [0, 0, 1, b+.02], [0, 1, 0, z+1.0], [0, 0, 0, 1.0]])))
    elif r.roof == "vault":
        n = 10 if fine() else 5
        w = x1-x0
        arc = [((x0+x1)/2+w/2*math.cos(math.pi*k/n), z+2.4*math.sin(math.pi*k/n)) for k in range(n+1)]
        lay(prism(sh, r.donor, arc, y0, y1))
        if detail() < 2:
            for k in range(5):
                y = y0+.2+(L-.4)*k/4
                lay(P.tube([(a, y, b+.04) for a, b in arc], .07, YELLOW if k % 2 else STEEL, 6))
    elif r.roof == "glass":
        n = 10 if fine() else 5
        w = x1-x0
        arc = [((x0+x1)/2+w/2*math.cos(math.pi*k/n), z+3.0*math.sin(math.pi*k/n)) for k in range(n+1)]
        ribs = 9 if detail() < 2 else 2
        gl = "glassclear" if fine() else pal("#7E9A86", .15)
        for a, b in zip(arc, arc[1:]):
            lay(Mesh().add([(a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])], [(3, 2, 1, 0)], gl))
        for y, f in ((y0, 1), (y1, 0)):
            v = [(a, y, b) for a, b in arc]
            lay(Mesh().add(v, [tuple(range(n+1)) if f else tuple(range(n+1))[::-1]], gl))
        if detail() < 2:
            for k in range(ribs):
                y = y0+L*k/(ribs-1)
                lay(P.tube([(a, y, b) for a, b in arc], .07, pal(W.CREAM), 6))
            for a, b in arc[::2]:
                lay(P.rod((a, y0, b), (a, y1, b), .045, pal(W.CREAM), 6))
    elif r.roof == "stack":                                  # containers people live in
        lay(sh.box("soot", x1-x0, L, .2, ((x0+x1)/2, (y0+y1)/2, z+.1)))
        rng = np.random.default_rng(int(abs(r.y0)*10))
        names = ["orange", "cream", "blue", "green", "yellow", "mixed", "bone", "grey"]
        for lev in range(2):
            y = y0+.1+lev*.9
            while y < y1-2.4:
                w = rng.uniform(2.3, 2.9)
                d = rng.uniform(5.2, 6.8)
                cx = x1-d/2-rng.uniform(-.7, .5)-lev*.6
                if y+w < y1 and (lev == 0 or rng.random() < .75):
                    lay(sh.box(names[rng.integers(8)], d, w-.12, 2.5, (cx, y+w/2, z+.2+1.25+lev*2.55), skip="" if lev else "z"))
                    if detail() < 2 or lev:
                        lay(pane(cx+d/2, y+w/2, z+1.6+lev*2.55, 1, 1.2, 1.0, int(y*3+lev)))
                    if fine():
                        for q in (-1, 1):
                            lay(P.box(.1, .1, 2.5, DARK, 0, (cx+d/2, y+w/2+q*(w/2-.1), z+1.45+lev*2.55)))
                        if rng.random() < .5:
                            lay(P.box(.9, .7, .6, pal(W.GREYP), .04, (cx-d/2+.8, y+w/2, z+2.75+lev*2.55)))
                y += w
    elif r.roof == "fuselage":                               # half of somebody's liner, used as an attic
        R, cx = 2.7, x1-3.2
        lay(sh.box("soot", x1-x0, L, .2, ((x0+x1)/2, (y0+y1)/2, z+.1)))
        d = sh.drum("bone", [(R*.8, 0), (R, .25), (R, L-1.2), (R*.96, L)], 24, cap0=True, cap1=True)
        lay(d.turned("x", -90).at(cx, y0-.4, z+2.95))
        if detail() < 2:
            for k in range(7):
                y = y0+1.1+k*(L-2)/6.5
                lay(P.lathe([(R, -.05), (R+.07, 0), (R, .05)], STEEL if k % 2 else YELLOW, 24).turned("x", 90).at(cx, y-1.0, z+2.95))
                g = far_port(.32, lit(k+3)) if fine() else P.cyl(.35, .05, lit(k+3), 8)
                lay(g.turned("y", 90).at(cx+R-.03, y, z+3.05))
            for y in np.linspace(y0+1, y1-1, 4):
                lay(P.box(R*1.7, .3, .9, YELLOW, 0, (cx, y, z+.62)))
