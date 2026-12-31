"""Parts the Wren and Gannet share, so both read as Dray & Sons: paint, cab, wings, windows, furniture.

Build axes: +X starboard, +Y nose, +Z up. Meshes come back in ship coordinates unless a comment says otherwise.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal

IVORY, FOREST, TILEGREY, OLIVE = "#E4DDD2", "#1F4A38", "#6B655E", "#7C7F45"
CABINET, WORKTOP, LINEN = pal("#DAD7CF", .45), pal("#4A4845", .3), pal("#CFC7B4", .9)
BLUE, RUSSET, MEDBLUE = pal("#4C5E7C", .9), pal("#6B3B26", .6), pal("#3F6EA3", .5)


# ---------------------------------------------------------------- placing things on a hull
def on_hull(hull, s, q, out=0.0):
    """Frame on the skin: X along the ship (kept so text reads right), Y up the side, Z outwards."""
    p = np.array(hull.point(s, q, out))
    a, b = np.array(hull.point(s, max(0, q-.004))), np.array(hull.point(s, min(1, q+.004)))
    up = b-a if q <= .5 else a-b
    up /= np.linalg.norm(up)
    x = np.array([0, 1.0 if q <= .5 else -1.0, 0])
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, up, np.cross(x, up), p
    return m


def window_hole(hull, s, z, w=.5, h=.5, port=False):
    """(s0, s1, q0, q1) of a square window centred at s, z."""
    q = sorted((hull.q_at(s, z-h/2, port), hull.q_at(s, z+h/2, port)))
    return (round(s-w/2, 5), round(s+w/2, 5), *q)


def windows(ship, hull, holes, depth=.14, solid=True):
    """Glass, reveal and frame for each hole. The holes must also be given to skin() and room()."""
    for h in holes:
        s, q = (h[0]+h[1])/2, (h[2]+h[3])/2
        ship.outside.join(hull.patch(*h, "glass", None, thick=.02, gap=0, inner="glass", step=9))
        if detail() < 2:
            ship.outside.join(hull.jamb(*h, depth, GREY, step=9))
        if fine():
            w, t = h[1]-h[0], (h[3]-h[2])*hull.perimeter(s)
            ship.outside.join(P.ring(P.rounded(w+.12, t+.12, .06), P.rounded(w-.02, t-.02, .04), -.03, .035, STEEL), on_hull(hull, s, q))
        if solid and detail() == 0:
            a, b = hull.point(s, h[2]), hull.point(s, h[3])
            z0, z1 = min(a[2], b[2])-.6, max(a[2], b[2])+.4
            x = min(abs(a[0]), abs(b[0]))-.05
            ship.solid((math.copysign(x, a[0]), s-hull.o, (z0+z1)/2), (.2, h[1]-h[0]+.02, z1-z0))


# ---------------------------------------------------------------- paint
def band(reg, hull, line, half, color=FOREST, port=None, n=60):
    """Stripe along both sides. line: (s, z) points of its middle."""
    ss = np.linspace(line[0][0], line[-1][0], n)
    zz = np.interp(ss, [p[0] for p in line], [p[1] for p in line])
    for side in ((False, True) if port is None else (port,)):
        lo = [(s, hull.q_at(s, z-half, side)) for s, z in zip(ss, zz)]
        hi = [(s, hull.q_at(s, z+half, side)) for s, z in zip(ss, zz)]
        reg.poly(lo+hi[::-1], color, rough=.5)
        reg.line(lo, 1.5, "#2A2723", alpha=.35)
        reg.line(hi, 1.5, "#2A2723", alpha=.35)


def zrect(reg, hull, s0, s1, z0, z1, color, port=None, **k):
    """Painted rectangle on one or both sides, given by height."""
    for side in ((False, True) if port is None else (port,)):
        ss = np.linspace(s0, s1, 9)
        reg.poly([(s, hull.q_at(s, z0, side)) for s in ss]+[(s, hull.q_at(s, z1, side)) for s in ss[::-1]], color, **k)


def label(reg, hull, text, s, z, px, color, port=None, **k):
    for side in ((False, True) if port is None else (port,)):
        reg.text(text, s, hull.q_at(s, z, side), px, color, turn=side, **k)


def paint_hull(reg, hull, step, belly, cap, seed=3, rows=18):
    """The Dray base coat: panels, tile belly up to height `belly`, grey nose cap from s = `cap`, dirt."""
    rng = np.random.default_rng(seed)
    s = [hull.s0]
    while s[-1] < hull.s1-step*.8:
        s.append(s[-1]+step*float(rng.uniform(.7, 1.3)))
    s[-1] = hull.s1
    reg.panels(s, list(np.linspace(0, 1, rows+1)), rivet=True, tone=.03)
    for side in (False, True):                                    # belly tiles follow the hull
        for a, b in zip(s, s[1:]):
            m = (a+b)/2
            q = hull.q_at(m, belly, side)
            if side:
                reg.tiles(a, q, b, 1)
            else:
                reg.tiles(a, 0, b, q)
    reg.rect(cap, 0, hull.s1, 1, TILEGREY, rough=.75)
    for k in range(9):
        reg.seam([(cap, k/8), (hull.s1, k/8)])
    reg.seam([(cap, 0), (cap, 1)], 2.5)


def weather(reg, hull, n=160):
    reg.streaks(hull.s0+.5, .12, hull.s1-1, .88, n, length=(hull.s1-hull.s0)*.03)
    reg.chips(hull.s0, .1, hull.s1, .9, n)


# ---------------------------------------------------------------- wings and fins
_C = [0, .02, .06, .14, .3, .5, .75, 1]
_H = [0, .42, .68, .9, 1, .92, .58, .06]


def foil(sections, uv, c0=0.0, c1=1.0, edge=.09, top="paint", under="tile", nose="tilegrey", caps=True, uv_under=None):
    """Loft through sections of (leading edge, trailing edge, thickness, normal), root to tip.
    c0..c1 is the part of the chord to build, so a flap is the same call with the rest of the chord.
    uv(point) -> atlas position for the top, uv_under for `under` if that is "paint" too."""
    keep = sorted({c for c in _C if c0 < c < c1}.union({c0, c1}, {edge} if c0 < edge < c1 else ()))
    if detail() == 2:
        keep = sorted({c0, c1}.union({edge, .4} if c0 == 0 else ()))
    h = np.interp(keep, _C, _H)
    m, n = Mesh(), len(keep)
    pts = []
    for le, te, t, nrm in sections:
        le, te, nrm = (np.asarray(k, float) for k in (le, te, nrm))
        nrm = nrm/np.linalg.norm(nrm)
        pts.append(([le+(te-le)*c+nrm*t/2*q for c, q in zip(keep, h)], [le+(te-le)*c-nrm*t/2*q for c, q in zip(keep, h)]))
    le0, te0 = np.asarray(sections[0][0], float), np.asarray(sections[0][1], float)
    span = np.asarray(sections[-1][0], float)-le0
    flip = np.dot(np.cross(span, te0-le0), np.asarray(sections[0][3], float)) > 0

    def quad(v, mat, smooth, uv=uv):
        v = [p for k, p in enumerate(v) if np.linalg.norm(p-v[k-1]) > 1e-6]
        if len(v) > 2:
            v = v if flip else v[::-1]
            m.add(v, [range(len(v))], mat, [uv(p) for p in v] if mat == "paint" else None, smooth)
    for (ta, ba), (tb, bb) in zip(pts, pts[1:]):
        for k in range(n-1):
            le = keep[k+1] <= edge+1e-6
            quad([ta[k], tb[k], tb[k+1], ta[k+1]], nose if le else top, True)
            quad([ba[k], ba[k+1], bb[k+1], bb[k]], nose if le else under, True, uv_under or uv)
        quad([ta[-1], tb[-1], bb[-1], ba[-1]], DARK, False)
        if c0 > 0:
            quad([ta[0], ba[0], bb[0], tb[0]], DARK, False)
    if caps:
        for (t, b), first in ((pts[0], True), (pts[-1], False)):
            ring = list(t)+list(b[::-1])
            quad(ring if first else ring[::-1], nose if c0 == 0 else DARK, False)
    return _weld(m)


def _weld(m):
    """Merge repeated points so smooth shading runs across faces. Surfaces meeting at an edge still split by angle."""
    seen, ids, out = {}, [], Mesh()
    for p in m.v:
        k = tuple(round(c, 5) for c in p)
        if k not in seen:
            seen[k] = len(out.v)
            out.v.append(p)
        ids.append(seen[k])
    done = set()
    for i, mat, s, u in m.f:
        j = tuple(ids[k] for k in i)
        if len(set(j)) == len(j) and frozenset(j) not in done:
            done.add(frozenset(j))
            out.f.append((j, mat, s, u))
    return out


def mix(a, b, t):
    """Section part way between two foil sections."""
    return tuple(np.asarray(p, float)+(np.asarray(q, float)-np.asarray(p, float))*t for p, q in zip(a, b))


# ---------------------------------------------------------------- cab
def cab(ship, sill, roof, skirt, z_sill, z_roof, z_skirt, bar=.05, over=.16, thick=.09, blank=0, inner=True, back_z=None):
    """The raised Dray cab: dark panes in a grey frame over a green skirt, flat roof that overhangs.
    sill, roof, skirt: starboard (x, y) points, rear to front; the port side is mirrored and the plan must be convex.
    back_z: where the rear wall starts, if a doorway passes below it.
    blank: how many panes at the rear of each side are solid panels instead of glass."""
    def loop(p):
        return [tuple(q) for q in p]+[(-x, y) for x, y in p[::-1] if x > 1e-6]
    a, b, c = loop(sill), loop(roof), loop(skirt)
    n, out = len(a), ship.outside
    A, B, C = ([(x, y, z) for x, y in r] for r, z in ((a, z_sill), (b, z_roof), (c, z_skirt)))
    for k in range(n):
        j = (k+1) % n
        back = j == 0
        if back and back_z is not None:
            w = np.interp(back_z, [z_sill, z_roof], [a[0][0], b[0][0]])
            wall = [(-w, a[0][1], back_z), (w, a[0][1], back_z), B[j], B[k]]
            for m, mat, dy in ((out, WHITE, 0), (ship.inside, "lining", .02)):
                m.add([(x, y+dy, z) for x, y, z in wall], [(0, 1, 2, 3)[::1 if m is out else -1]], mat)
            continue
        out.add([C[k], C[j], A[j], A[k]], [(0, 1, 2), (0, 2, 3)], WHITE if back else GREEN)
        solid = back or k < blank or k >= n-1-blank
        out.add([A[k], A[j], B[j], B[k]], [(0, 1, 2, 3)], WHITE if solid else "glass")
        if inner:                                                  # the same walls seen from the seats
            s = lambda p: (p[0]*(1-.05/max(1, abs(a[0][0]))), p[1]-.04 if p[1] > 0 and not back else p[1]+.02, p[2])
            ship.inside.add([s(C[k]), s(C[j]), s(A[j]), s(A[k])], [(2, 1, 0), (3, 2, 0)], "lining")
            if solid:
                ship.inside.add([s(A[k]), s(A[j]), s(B[j]), s(B[k])], [(3, 2, 1, 0)], "lining")
    if detail() < 2:
        for k in range(n):
            out.join(P.rod(A[k], B[k], bar, GREY, 6))
            if k < n-1:
                out.join(P.rod(A[k], A[k+1], bar*1.1, GREY, 6))
                out.join(P.rod(B[k], B[k+1], bar, GREY, 6))
    cy = sum(p[1] for p in b)/n
    ol = [(x+math.copysign(over, x) if abs(x) > 1e-6 else 0, y+(over if y > cy else -over*.5)) for x, y in b]
    out.join(P.slab(ol, z_roof, z_roof+thick, WHITE, GREEN))
    if inner:
        ship.inside.add([(x*.98, y, z_roof-.02) for x, y in b], [tuple(range(n))[::-1]], "lining")
    return a, b


def bells(ship, places, y, r, length, seat=None):
    """Main rockets at (x, z) places with mouths at y, firing aft."""
    for i, (x, z) in enumerate(places):
        ship.outside.join(P.bell(r, length).moved(chain(T(x, y, z), rot("x", -90))))
        ship.engine(f"engine_main_{i+1}", (x, y, z), (0, -1, 0), r, thrust=round(1/len(places), 4))


def thruster(ship, hull, name, s, q, pitch=.2, r=.07, rows=2, cols=2, engine=True):
    m = on_hull(hull, s, q, .0)
    if detail() < 2:
        ship.outside.join(P.thruster_block(rows, cols, pitch, r), m)
    if engine:
        ship.engine(name, m[:3, 3]+m[:3, 2]*.05, m[:3, 2], r, "small")


# ---------------------------------------------------------------- furniture; back against -Y unless said, front +Y
def cupboard(w, d, h, z=0, doors=2, mat=CABINET, handle=RED):
    m = P.box(w, d, h, mat, .012, (0, d/2, z+h/2))
    if fine():
        dw = w/doors
        for k in range(doors):
            x = -w/2+dw*(k+.5)
            m.join(P.box(dw-.03, .018, h-.05, mat, .006, (x, d+.006, z+h/2)))
            m.join(P.box(.13, .03, .025, handle, .006, (x, d+.025, z+h-.09 if z < 1 else z+.08)))
    return m


def galley(w=2.0, d=.55, upper=True):
    """Worktop, cupboards, sink, kettle, mugs and a plant. The wall is at y = 0. upper=False leaves the wall free for windows."""
    n = max(2, round(w/.55))
    m = cupboard(w, d-.04, .84, .06, n, handle=DARK)
    m.join(P.box(w+.02, d, .04, WORKTOP, .008, (0, d/2, .92)))
    if upper:
        m.join(cupboard(w, .32, .55, 1.45, n))
    if fine():
        if upper:
            m.join(P.box(w-.1, .03, .02, "light", 0, (0, .25, 1.435)))
            m.join(P.rod((-w*.35, .05, 1.34), (w*.1, .05, 1.34), .008, STEEL, 6))
        m.join(P.box(.42, .32, .012, STEEL, .004, (w*.22, d/2, .945)))
        m.join(P.tube([(w*.22, .08, .94), (w*.22, .08, 1.2), (w*.22, .25, 1.2), (w*.22, .25, 1.14)], .013, STEEL, 8, .06))
        kx = -w*.18
        m.join(P.box(.4, .36, .01, BLACK, 0, (kx, d/2, .945)))
        m.join(P.lathe([(.075, .95), (.09, 1.0), (.07, 1.09), (.02, 1.12), (0, 1.13)], RED, 14, True).at(kx, d/2, 0))
        m.join(P.tube([(kx-.07, d/2, 1.08), (kx-.05, d/2, 1.2), (kx+.05, d/2, 1.2), (kx+.07, d/2, 1.08)], .01, BLACK, 6, .04))
        for k, c in enumerate(("#B8923A", "#8F8E88", "#E4DDD2", "#9A2F22")):
            m.join(P.cyl(.04, .09, pal(c, .4), 10).at(-w*.3+k*.12, .08 if upper else .12, 1.22 if upper else .94))
        m.join(plant().at(w*.42, d*.45, .94))
        m.join(P.box(.2, .012, .36, ORANGE, .004, (w*.1, d+.03, .62)))
    return m


def plant():
    m = P.lathe([(.05, 0), (.07, .1), (.06, .1)], RED, 10, True, True)
    leaf = pal("#4C6B3C", .7)
    for k in range(9):
        a = k*2.4
        x, y, r = math.cos(a), math.sin(a), .10+.03*(k % 3)
        v = [(0, 0, .09), (x*r*.5-y*.018, y*r*.5+x*.018, .2), (x*r, y*r, .17), (x*r*.5+y*.018, y*r*.5-x*.018, .2)]
        m.add(v, [(0, 1, 2, 3), (3, 2, 1, 0)], leaf)
    return m


def bunk(length=1.95, width=.75, levels=2, first=.45, gap=1.0, cover=BLUE, drawers=True):
    """Bunks along X with the wall at y = 0: mattress, blanket, pillow, rail, drawers, curtain, red rungs."""
    m = Mesh()
    for k in range(levels):
        z = first+k*gap
        m.join(P.box(length, width, .1, CABINET, .015, (0, width/2, z-.05)))
        m.join(P.box(length, .03, .2, CABINET, .01, (0, width, z)))
        m.join(P.box(length-.08, width-.08, .13, LINEN, .04, (0, width/2, z+.065)))
        m.join(P.box(length*.62, width-.05, .05, cover if k % 2 == 0 else ORANGE, .02, (length*.16, width/2, z+.15)))
        if fine():
            m.join(P.box(.32, width*.65, .1, WHITE, .045, (-length/2+.24, width/2, z+.17)))
            m.join(P.tube([(length*.1, width, z+.08), (length*.1, width, z+.3), (length*.42, width, z+.3), (length*.42, width, z+.08)], .014, STEEL, 6, .05))
            m.join(curtain(.42, .75).at(-length/2+.22, width+.02, z+.1))
            m.join(P.rod((-length/2, width+.02, z+.86), (length/2, width+.02, z+.86), .01, STEEL, 6))
            m.join(P.box(.16, .05, .05, "lightwarm", .01, (-length/2+.12, .04, z+.55)))
    if drawers:
        m.join(P.box(length, width-.05, first-.12, CABINET, .01, (0, (width-.05)/2, (first-.1)/2)))
        if fine():
            for x in (-length/4, length/4):
                m.join(P.box(length/2-.05, .02, first-.2, CABINET, .006, (x, width-.045, (first-.1)/2)))
                m.join(P.box(.16, .03, .025, DARK, .006, (x, width-.03, (first-.1)*.75)))
    m.join(P.box(.04, width, first+levels*gap-.1, CABINET, .01, (length/2+.02, width/2, (first+levels*gap-.1)/2)))
    if fine() and levels > 1:
        for k in range(int((first+gap)/.3)):
            m.join(P.handle(.26, RED, .012, .05).turned("x", -90).at(length/2-.2, width+.012, .3+k*.3))
    return m


def curtain(w, h, mat="canvas", folds=5):
    """Hanging cloth, top at z = h, facing +Y and -Y."""
    n = folds*4
    xs = np.linspace(-w/2, w/2, n+1)
    y = .03*np.sin(np.linspace(0, folds*2*math.pi, n+1))
    v = [(x, d, z) for z in (0, h) for x, d in zip(xs, y)]
    f = [(k, k+1, n+2+k, n+1+k) for k in range(n)]
    m = Mesh().add(v, f, mat, smooth=True)
    return m.join(m.flipped())


def table(w=.75, d=1.1, stools=4):
    m = P.box(w, d, .04, "wood", .012, (0, 0, .74))
    m.join(P.cyl(.045, .72, STEEL, 12)).join(P.cyl(.22, .03, DARK, 16))
    for k in range(stools):
        x, y = (-1, 1)[k % 2]*(w/2+.26), (0 if stools < 3 else (-1, 1)[k//2]*d*.27)
        m.join(stool().at(x, y))
    if fine():
        m.join(P.cyl(.04, .09, RED, 10).at(-.15, .2, .76)).join(P.cyl(.04, .09, WHITE, 10).at(.18, -.1, .76))
        m.join(P.box(.2, .14, .012, BLACK, .003, (.05, .3, .767)))
    return m


def stool():
    m = P.cyl(.16, .02, DARK, 14).join(P.cyl(.025, .44, STEEL, 8))
    return m.join(P.cyl(.17, .06, BLUE, 16, bevel=.02).at(z=.42))


def medbed(length=2.0, width=.72, arm=True):
    """Medical bed along X, head at -X, monitor on an arm behind it."""
    m = P.box(length*.5, width*.55, .34, CABINET, .03, (0, 0, .25)).join(P.box(length*.7, width*.7, .08, DARK, .02, (0, 0, .04)))
    m.join(P.box(length, width, .08, STEEL, .02, (0, 0, .6)))
    m.join(P.box(length*.62, width-.04, .11, MEDBLUE, .04, (length*.18, 0, .69)))
    m.join(P.box(length*.36, width-.04, .11, MEDBLUE, .04).turned("y", 18).at(-length*.31, 0, .74))
    if fine():
        m.join(P.box(.28, width*.6, .09, WHITE, .04).turned("y", 18).at(-length*.4, 0, .86))
        for y in (-1, 1):
            m.join(P.tube([(-.25, y*width/2, .62), (-.25, y*width/2, .92), (.35, y*width/2, .92), (.35, y*width/2, .62)], .014, STEEL, 6, .06))
        if arm:
            m.join(P.rod((-length/2-.08, width*.4, 0), (-length/2-.08, width*.4, 1.75), .02, STEEL, 8))
            m.join(P.box(.05, .42, .3, BLACK, .012, (-length/2-.03, width*.18, 1.5)))
            m.join(P.box(.006, .36, .24, pal("#2E8A6A", .3), 0, (-length/2, width*.18, 1.5)))
            m.join(P.box(.09, .07, .16, pal("#C9D8DC", .3), .02, (-length/2-.08, width*.48, 1.66)))
    return m


def locker(w=.5, d=.5, h=1.95, stripe=GREEN):
    m = cupboard(w, d, h, .02, 1)
    return m.join(P.box(w*.9, .01, .08, stripe, 0, (0, d+.02, h*.8))) if fine() else m


def rack(w=1.2, d=.4, h=1.8, n=4, fill=True, seed=1):
    """Open shelves with boxes held by a yellow bar."""
    rng, m = np.random.default_rng(seed), Mesh()
    for x in (-w/2, w/2):
        for y in (.02, d-.02):
            m.join(P.box(.035, .035, h, GREY, 0, (x, y, h/2)))
    for k in range(n):
        z = .12+k*(h-.2)/n
        m.join(P.box(w, d, .025, STEEL, 0, (0, d/2, z)))
        if fine() and fill:
            x = -w/2+.05
            while x < w/2-.22:
                bw = float(rng.uniform(.16, .32))
                bh = float(rng.uniform(.14, .28))
                c = ("#2F5A47", "#A39A84", "#D9D4C6", "#B5602F", "#3F6EA3")[int(rng.integers(5))]
                m.join(P.box(min(bw, w/2-x)-.03, d*.8, bh, pal(c, .7), .01, (x+bw/2, d/2, z+.013+bh/2)))
                x += bw
            m.join(P.rod((-w/2, d, z+.16), (w/2, d, z+.16), .01, YELLOW, 6))
    return m


def fuse_shelf(n=8, w=.8):
    """Glass fuses on a wall board, wall at y = 0. Same board as the Tern's engineer's bay."""
    m = P.box(w, .06, .62, DARK, .01, (0, .03, 1.35))
    for k in range(n):
        x, z = (k % 4-1.5)*w/4.6, 1.5-(k//4)*.28
        m.join(P.cyl(.035, .16, "lightamber" if k % 5 else "lightwarm", 10).at(x, .1, z-.08))
        for e in (-.1, .08):
            m.join(P.cyl(.042, .025, STEEL, 10).at(x, .1, z+e))
    return m.join(P.box(w, .02, .05, YELLOW, 0, (0, .065, 1.69)))


def unit(w=.6, d=.6, h=1.1, color="#C9C5BB", lamps=3):
    """A ship system in a box on pull-out rails, wall at y = 0."""
    m = P.box(w, d, h, pal(color, .5), .03, (0, d/2, .1+h/2)).join(P.box(w+.06, d, .08, DARK, .01, (0, d/2, .05)))
    if fine():
        for k in range(6):
            m.join(P.box(w*.7, .01, .02, DARK, 0, (0, d+.004, .3+k*.05)))
        for k in range(lamps):
            m.join(P.box(.03, .012, .03, ("lightgreen", "lightgreen", "lightamber")[k % 3], 0, (-w*.3+k*.08, d+.004, h-.02)))
        m.join(P.handle(w*.5, YELLOW).turned("x", -90).at(0, d, h*.72))
    return m


# ---------------------------------------------------------------- cockpit
def pilot_seat():
    """The kit seat with a russet headrest and a canvas map pocket behind."""
    m = P.seat(cushion="canvas", trim="leather")
    if fine():
        m.join(P.box(.34, .03, .24, "canvas", .01).turned("x", 10).at(0, -.37, .72))
        m.join(P.box(.2, .012, .24, GREEN, 0).turned("x", 10).at(-.04, -.365, .86))
    return m


def dash(ship, screens, at, w=1.7, h=.36, depth=.4, levers=0, floor=None):
    """Instrument board facing aft (-Y) with a brown glare shield. at: middle of its lower edge.
    screens: names, port to starboard. Each is its own part, screen_<name>, so the interface can draw on it."""
    names, screens = screens, len(screens)
    x0, y0, z0 = at
    ins = ship.inside
    tilt = 14
    face = lambda x, z, out=0.0: chain(T(x0+x, y0, z0), rot("x", -tilt), T(0, -out, z))
    ins.join(P.box(w, .05, h, pal("#3E3F3E", .6), .01), face(0, h/2))
    ins.join(P.box(w+.06, depth, .06, "leather", .025, (x0, y0+depth/2-.06, z0+h+.02)))
    if floor is not None:
        ins.join(P.box(w, .05, z0-floor, pal("#6A6A66", .7), 0, (x0, y0+.18, (z0+floor)/2)))
    sw, sh = .3, .22
    for k in range(screens):
        x = (k-(screens-1)/2)*(sw+.1)
        ins.join(P.box(sw+.05, .03, sh+.05, BLACK, .008), face(x, h*.54, .03))
        p = ship.part(f"screen_{names[k]}", face(x, h*.54, .049)[:3, 3], where="inside")
        c = [(-sw/2, 0, -sh/2), (sw/2, 0, -sh/2), (sw/2, 0, sh/2), (-sw/2, 0, sh/2)]
        p.add(c, [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
        p.v = [tuple(q) for q in (np.asarray(p.v) @ rot("x", -tilt)[:3, :3].T)]
        ship.screen(f"screen_{names[k]}", p, (sw, sh))
    if fine():
        edge = screens*(sw+.1)/2+.05
        for s in (-1, 1):
            k = 0
            while edge+.05+k*.11 < w/2-.04 and k < 6:
                for r in (0, 1):
                    m = chain(face(s*(edge+.04+k*.11), h*.36+r*.12, .025), rot("x", 90))
                    ins.join(P.cyl(.045, .012, STEEL, 14), m).join(P.cyl(.038, .015, BLACK, 14), m)
                    ins.join(P.box(.005, .05, .003, WHITE, 0, (0, .01, .017)), chain(m, rot("z", 40*k-60*r)))
                k += 1
        for k in range(int(w/.09)):
            ins.join(P.box(.012, .03, .02, STEEL if k % 5 else RED, 0), face(-w/2+.06+k*.09, .035, .03))


def console(ship, at, levers=2, length=.9, h=.62):
    """Centre pedestal along Y with one lever per engine (each its own moving part), toggles, mug, clipboard."""
    x, y, z = at
    ins = ship.inside
    ins.join(P.box(.34, length, h, pal("#6A6A66", .6), .02, (x, y, z+h/2)))
    ins.join(P.box(.32, length*.6, .02, pal("#2E2F2E", .6), .005, (x, y+length*.18, z+h+.01)))
    for k in range(levers):
        lx = x+(k-(levers-1)/2)*.07
        p = ship.part(f"lever_{k+1}", (lx, y+length*.3, z+h), where="inside")
        p.join(P.rod((0, 0, 0), (0, 0, .17), .007, STEEL, 6)).join(P.box(.045, .05, .04, YELLOW, .01, (0, 0, .19)))
        ship.moves(p, f"lever_{k+1}", turn=-50, axis="x")
    if fine():
        for r in range(2):
            for k in range(5):
                ins.join(P.cyl(.007, .035, RED if (r, k) == (0, 4) else STEEL, 6).at(x-.12+k*.06, y+.02+r*.07, z+h+.02))
        ins.join(P.cyl(.04, .1, WHITE, 12).at(x-.08, y-length*.3, z+h))
        ins.join(P.box(.16, .22, .008, WHITE, 0, (x+.07, y-length*.3, z+h+.006)))


def stick(ship, name, at):
    """Side stick on a short post, moving like the Tern's: pitch at the base, roll in the grip. at: its base."""
    ship.inside.join(P.cyl(.03, .02, BLACK, 10).at(*at))
    a = ship.part(f"stick_pitch_{name}", at, where="inside")
    a.join(P.rod((0, 0, 0), (0, .01, .09), .009, STEEL, 6))
    ship.moves(a, "stick_pitch", turn=-14, axis="x", rest=.5)
    b = ship.part(f"stick_roll_{name}", (at[0], at[1]+.01, at[2]+.09), parent=a.name, where="inside")
    b.join(P.rod((0, 0, 0), (0, 0, .04), .009, STEEL, 6)).join(P.box(.035, .045, .1, BLACK, .012, (0, .002, .07)))
    ship.moves(b, "stick_roll", turn=100, axis="y", rest=.5)


def overhead(ship, at, w=.9, d=.45):
    """Panel of toggles hung under the cab roof, tilted towards the seats."""
    m = P.box(w, d, .06, pal("#2E2F2E", .6), .015)
    if fine():
        for j in range(4):
            for k in range(int(w/.08)):
                red = (j*7+k*3) % 17 == 0
                m.join(P.box(.02 if red else .009, .014, .03, RED if red else STEEL, 0, (-w/2+.06+k*.08, -d/2+.07+j*.1, -.045)))
        for k, c in enumerate(("lightred", "lightgreen", "lightgreen", "lightamber")):
            m.join(P.box(.03, .012, .01, c, 0, (-w/4+k*.14, d/2-.03, -.033)))
    ship.inside.join(m.turned("x", 20).at(*at))


def grab(ship, at, length=.3, m=None):
    ship.inside.join(P.handle(length, YELLOW), chain(T(*at), m if m is not None else np.eye(4)))


# ---------------------------------------------------------------- room dressing
def ceiling_lights(ship, name, x, y0, y1, z, every=2.4, length=1.1, energy=1.0, color="#FFF4E0"):
    """Twin strips along the ceiling with a real lamp between each pair."""
    n = max(1, round((y1-y0)/every))
    for k in range(n):
        y = y0+(y1-y0)*(k+.5)/n
        for s in (-1, 1) if x else (0,):
            ship.inside.join(P.strip_light(min(length, (y1-y0)/n*.8), .1).at(s*x, y, z))
        ship.lamp(f"light_{name}_{k+1}", (0, y, z-.2), color, energy, max(5, every*2.2))


def strap_rail(ship, hull, s0, s1, z, inset=.16, sides=(1, -1), mat=GREEN):
    """Green rail with black studs along the hull lining."""
    n = max(1, round((s1-s0)/1.6))
    for side in sides:
        for k in range(n):
            a, b = s0+(s1-s0)*k/n, s0+(s1-s0)*(k+1)/n
            p = [(side*hull.half_width(s, z, inset), s-hull.o, z) for s in (a+.03, b-.03)]
            m = P.between(*p)
            ln = float(np.linalg.norm(np.subtract(*p)))
            ship.inside.join(P.box(.035, .1, ln, mat, .008, (0, 0, ln/2)) if abs(m[2, 1]) > .5 else P.box(.1, .035, ln, mat, .008, (0, 0, ln/2)), m)
            if fine():
                ship.inside.join(P.cyl(.025, .05, BLACK, 8).turned("y", -90*side).at(p[0][0], (p[0][1]+p[1][1])/2, z))


def against(hull, s, z, side, m, inset=.15, deep=.0):
    """Put furniture with its back at y = 0 against the hull side. deep: how far off the wall."""
    x = side*(min(hull.half_width(s, z, inset), hull.half_width(s, z+1.6, inset))-deep)
    return m.turned("z", 90*side).at(x, s-hull.o, z)


def cove(ship, hull, s0, s1, z, inset=.14, mat="lining", step=.6):
    """Closes the slit between room()'s side lining and its ceiling where the hull curves in."""
    m, ss = Mesh(), hull.lines(step, (), s0, s1)
    q = hull.q_at((s0+s1)/2, z)
    for a, b in zip(ss, ss[1:]):
        v = [hull.point(s, q, -inset+.004) for s in (a, b)]+[(max(.05, hull.half_width(s, z, inset-.03)), s-hull.o, z) for s in (b, a)]
        v = [(p[0]+(.0 if k < 2 else .01), p[1], p[2]) for k, p in enumerate(v)]
        m.add(v, [(0, 1, 2, 3), (3, 2, 1, 0)], mat)
    ship.inside.join(m).join(m.mirrored())


# ---------------------------------------------------------------- lettering inside
_GLYPHS = {}


def letters(text, height, mat, font="Barlow-SemiBold.ttf"):
    """Flat lettering cut from the kit's font, centred on the origin and read from +Y (wall at y = 0)."""
    import os
    import bpy
    from shipkit.paint import FONTS
    if text not in _GLYPHS:
        cu = bpy.data.curves.new("sign", "FONT")
        cu.font = bpy.data.fonts.load(os.path.join(FONTS, font), check_existing=True)
        cu.body, cu.align_x, cu.align_y, cu.resolution_u = text, "CENTER", "CENTER", 1
        ob = bpy.data.objects.new("sign", cu)
        me = ob.to_mesh()
        v = np.array([tuple(q.co) for q in me.vertices])
        v[:, :2] -= (v[:, :2].min(0)+v[:, :2].max(0))/2
        f = []
        for p in me.polygons:
            i = list(p.vertices)
            a, b, c = v[i[0]], v[i[1]], v[i[2]]
            f.append(i if np.cross(b-a, c-a)[2] > 0 else i[::-1])
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        _GLYPHS[text] = v/np.ptp(v[:, 1]), f
    v, f = _GLYPHS[text]
    return Mesh().add([(-x*height, 0, y*height) for x, y, _ in v], f, mat)


def sign(text, height=.1, plate=GREEN, ink=WHITE):
    """Wall plate with a name on it, back at y = 0, facing +Y."""
    if not fine():
        return Mesh()
    m = letters(text, height, ink)
    a, b = m.bounds()
    return m.at(0, .017, 0).join(P.box(b[0]-a[0]+height*1.6, .015, height*2.1, plate, .004, (0, .0075, 0)))
