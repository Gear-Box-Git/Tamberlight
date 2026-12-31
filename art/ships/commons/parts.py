"""Painted walls with holes, windows and roofs for the Commons."""
import math
import zlib
import numpy as np
from shipkit import Mesh, T, detail, fine, prims as P
from shipkit.mats import DARK, STEEL, YELLOW, pal
from stray import patchwork as W


def pwall(sh, name, o, u, v, L, H, holes=()):
    """Painted sheet from corner o along u and v, seen from the u x v side. holes: (u0, u1, v0, v1)."""
    r = sh.reg[name]
    SW, SH = r.a[1], r.b[1]
    o, u, v = (np.asarray(q, float) for q in (o, u, v))
    cuts = [L*k/math.ceil(L/SW-1e-6) for k in range(math.ceil(L/SW-1e-6)+1)]
    us = sorted({*cuts, *(min(L, max(0, e)) for h in holes for e in h[:2])})
    kv = min(1, SH/H)
    m = Mesh()
    sd = zlib.crc32(repr([round(float(c), 1) for c in (*o, L, H)]).encode())
    for a, b in zip(us, us[1:]):
        if b-a < 1e-4:
            continue
        i = max(k for k, c in enumerate(cuts[:-1]) if c <= a+1e-6)
        room = SW-(cuts[i+1]-cuts[i])
        off = ((sd+i*7919) % 997)/997*room-cuts[i]
        vo = (sd//997 % 991)/991*(SH-H*kv)
        z = 0.0
        for c, d in sorted((max(0, h[2]), min(H, h[3])) for h in holes if h[0] < (a+b)/2 < h[1])+[(H, H)]:
            if c-z > 1e-4:
                q = ((a, z), (b, z), (b, c), (a, c))
                m.add([o+u*x+v*y for x, y in q], [(0, 1, 2, 3)], "paint", [r.uv(x+off, vo+y*kv) for x, y in q])
            z = max(z, d)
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
    m = P.window(w+.1, h+.1, frame, "glass" if real and fine() else lit(k), .1, .08, .07)
    # stand it upright: its own +Z becomes the outward side, its own +Y becomes up
    t = np.array([[0, 0, sg, x], [sg, 0, 0, y], [0, 1, 0, z], [0, 0, 0, 1.0]])
    return m.moved(t)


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
        lay(sh.prism(r.donor, [(x0, z), (x1, z), (x1, z+.15), (mid, z+2.3), (x0, z+.15)], y0, y1))
        if detail() < 2:
            lay(P.rod((mid, y0-.1, z+2.33), (mid, y1+.1, z+2.33), .09, STEEL, 6))
    elif r.roof == "gable_x":
        n = 2
        for k in range(n):
            a, b = y0+L*k/n, y0+L*(k+1)/n
            m = sh.prism(r.donor if k else r.front, [(a, z), (b, z), (b, z+.1), ((a+b)/2, z+1.9), (a, z+.1)], -x1, -x0)
            lay(m.turned("z", 90))
    elif r.roof == "saw":
        n = 4
        for k in range(n):
            a, b = y0+L*k/n, y0+L*(k+1)/n
            lay(sh.prism(r.donor, [(a, z), (b, z), (b, z+1.9), (a, z+.1)], -x1, -x0).turned("z", 90))
            if detail() < 2:
                w = (x1-x0-.8)/4
                for j in range(4):
                    c = x0+.4+w*(j+.5)
                    lay(P.window(w-.1, 1.3, YELLOW, lit(k*5+j), .1, .05, .07).moved(np.array([[-1, 0, 0, c], [0, 0, 1, b+.02], [0, 1, 0, z+1.0], [0, 0, 0, 1.0]])))
    elif r.roof == "vault":
        n = 10 if fine() else 5
        w = x1-x0
        arc = [((x0+x1)/2+w/2*math.cos(math.pi*k/n), z+2.4*math.sin(math.pi*k/n)) for k in range(n+1)]
        lay(sh.prism(r.donor, arc, y0, y1))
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
                    lay(sh.box(names[rng.integers(8)], d, w-.12, 2.5, (cx, y+w/2, z+.2+1.25+lev*2.55), skip="z"))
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
                g = W.porthole(.32, lit(k+3)) if fine() else P.cyl(.35, .05, lit(k+3), 8)
                lay(g.turned("y", 90).at(cx+R-.03, y, z+3.05))
            for y in np.linspace(y0+1, y1-1, 4):
                lay(P.box(R*1.7, .3, .9, YELLOW, 0, (cx, y, z+.62)))
