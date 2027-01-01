"""Tern cockpit: everything seen from inside the cab. The glass, outer frames and roof slab are in outside.py.

Order: shell, headliner, dash, centre console, overhead panel, side consoles, seats, back of the cab.
The pilot must see over the dash and read all four screens, so nothing here rises above SILL_Z in
front of a seat, and the levers and sticks stay below the line from EYE to every screen.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.print import printed
from shipkit.mats import BLACK, DARK, GREEN, RED, STEEL, WHITE, YELLOW, pal
from . import cockpit_parts as C, dims
from .cockpit_parts import CREAM, EDGE, FRAME, PANEL, PANEL2, PAPER, RUSSET, SHELL, SOFT, face, label, rivets, toward
from .inside_parts import books
from .dims import CAB, CAB_ROOF, CAB_SILL, HULL, PILOT_S, PILOT_X, ROOF_Z, SILL_Z, Y

BACK, FRONT = 31.62, 36.0                       # bulkhead the cab starts at, end of the footwell
CEIL = 3.375
MIDDLE = (0, Y(33.6), 2.35)                     # every lining faces this point
EYE = (PILOT_X, Y(PILOT_S+.12), dims.EYE_Z)
TOP = SILL_Z-.022                               # top of the dash
HEAD, HEAD2 = pal("#87877C", .8), pal("#6D6E66", .75)      # headliner, ribs


# ---------------------------------------------------------------- outline of the cab
def inset(poly, d):
    """Starboard half outline moved inwards by d, (s, x) from the back forward."""
    p = [np.array((x, s)) for s, x in poly]
    p = p+[np.array((-p[-1][0], p[-1][1]))]
    out = []
    for i in range(len(poly)):
        t1 = p[i+1]-p[i]
        t0 = p[i]-p[i-1] if i else t1
        n0, n1 = (np.array((-t[1], t[0]))/np.linalg.norm(t) for t in (t0, t1))
        m = (n0+n1)/np.linalg.norm(n0+n1)
        q = p[i]+m*d/np.dot(m, n0)
        out.append((float(q[1]), float(q[0])))
    return out


def plan(z, d):
    """Outline at height z above the sill."""
    t = (z-SILL_Z)/(ROOF_Z-SILL_Z)
    a, b = inset(CAB_SILL, d), inset(CAB_ROOF, d)
    return [(p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t) for p, q in zip(a, b)]


def loop(half):
    """Whole outline port to starboard as (x, s)."""
    return [(-x, s) for s, x in half]+[(x, s) for s, x in half[::-1]]


SILL_IN = inset(CAB_SILL, .12)


def wall_x(s, z=SILL_Z):
    """Half width of the lining. It drops straight from the sill and flares where the hull is wider."""
    x = float(np.interp(s, [p[0] for p in SILL_IN], [p[1] for p in SILL_IN]))
    x = min(x, max(.1, HULL.half_width(max(s, 31.4), SILL_Z, .1))) if s < 31.7 else x
    fade = float(np.clip((35.7-s)/.8, 0, 1))
    return x+max(0, HULL.half_width(s, z, .12)-x)*fade


def dash_far(x):
    """s of the inside of the sill at x."""
    p = inset(CAB_SILL, .15)[::-1]
    return float(np.interp(abs(x), [q[1] for q in p], [q[0] for q in p]))


def slabx(outline, x0, x1, mat, side=None):
    """Extrude an (s, z) outline from x0 to x1. Outline counter-clockwise seen from starboard."""
    m = P.slab([(Y(s), z) for s, z in outline], x0, x1, mat, side)
    return m.moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))


def shell(ship):
    m = ship.inside
    # floor, with a worn rubber mat down the middle
    ss = [31.35, 31.62, 32.2, 32.8, 33.4, 34.0, 34.6, 35.0, 35.4, 35.7, FRONT]
    for a, b in zip(ss, ss[1:]):
        wa, wb = wall_x(a, CAB)+.02, wall_x(b, CAB)+.02
        toward(m, [(-wa, Y(a), CAB), (wa, Y(a), CAB), (wb, Y(b), CAB), (-wb, Y(b), CAB)], "deck", MIDDLE)
    m.join(P.box(.86, 2.15, .010, SOFT, .004, (0, Y(32.75), CAB+.005)))
    for k in range(17):
        m.join(P.box(.80, .035, .005, "rubber", 0, (0, Y(31.8+k*.12), CAB+.0115)))
    ship.solid((0, Y((31.35+FRONT)/2), CAB-.05), (2*wall_x(31.6, CAB), FRONT-31.35, .1), kind="floor")

    # lining below the sill, all the way round
    P0 = loop(SILL_IN)
    zs = [CAB, 1.35, 1.55, 1.75, SILL_Z]
    cols = []
    for (x0, s0), (x1, s1) in zip(P0, P0[1:]):
        n = max(1, round(math.hypot(x1-x0, s1-s0)/.4))
        cols += [(x0+(x1-x0)*k/n, s0+(s1-s0)*k/n) for k in range(n)]
    cols.append(P0[-1])
    def low(c, z):
        x, s = c
        if s >= 35.7:
            return (x, Y(s), z)
        return (math.copysign(wall_x(s, z), x), Y(s), z)
    for a, b in zip(cols, cols[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            toward(m, [low(a, z0), low(b, z0), low(b, z1), low(a, z1)], "lining", MIDDLE, True)
    # end of the footwell
    toward(m, [(-.84, Y(FRONT), CAB), (.84, Y(FRONT), CAB), (.84, Y(FRONT-.08), 1.6), (-.84, Y(FRONT-.08), 1.6)], HEAD2, MIDDLE)
    # inner sill: a flat ledge with a rolled edge and rivets
    a, b = loop(inset(CAB_SILL, .012)), loop(inset(CAB_SILL, .135))
    e = loop(inset(CAB_SILL, .15))
    for i in range(len(a)-1):
        q = lambda p, z: (p[0], Y(p[1]), z)
        toward(m, [q(a[i], SILL_Z+.006), q(a[i+1], SILL_Z+.006), q(b[i+1], SILL_Z+.006), q(b[i], SILL_Z+.006)], FRAME, (0, Y(33.6), 9))
        toward(m, [q(b[i], SILL_Z+.006), q(b[i+1], SILL_Z+.006), q(e[i+1], SILL_Z-.006), q(e[i], SILL_Z-.006)], FRAME, MIDDLE)
        toward(m, [q(e[i], SILL_Z-.006), q(e[i+1], SILL_Z-.006), q(e[i+1], SILL_Z-.055), q(e[i], SILL_Z-.055)], FRAME, MIDDLE)
        toward(m, [q(e[i], SILL_Z-.055), q(e[i+1], SILL_Z-.055), low(P0[i+1], SILL_Z-.055), low(P0[i], SILL_Z-.055)], FRAME, (0, Y(33.6), 0))
        mid = lambda k: ((a[k][0]+b[k][0])/2, Y((a[k][1]+b[k][1])/2), SILL_Z+.006)
        m.join(rivets(mid(i), mid(i+1), (0, 0, 1), .085, .0065))

    # window posts, on the corners of the glass
    lo, hi = [loop(plan(z, .015)) for z in (SILL_Z, CEIL+.02)]
    lo2, hi2 = [loop(plan(z, .085)) for z in (SILL_Z, CEIL+.02)]
    n = len(lo)
    for k in range(n):
        t = np.subtract(lo[min(k+1, n-1)], lo[max(k-1, 0)])
        t = np.array((*(t/np.linalg.norm(t)), 0))
        w = .05 if 0 < k < n-1 else .045
        o0, o1 = np.array((lo[k][0], Y(lo[k][1]), SILL_Z)), np.array((hi[k][0], Y(hi[k][1]), CEIL+.02))
        i0, i1 = np.array((lo2[k][0], Y(lo2[k][1]), SILL_Z)), np.array((hi2[k][0], Y(hi2[k][1]), CEIL+.02))
        ring = lambda o, i: [o-t*w, i-t*w*.72, i+t*w*.72, o+t*w]
        r0, r1 = ring(o0, i0), ring(o1, i1)
        for j in range(3):
            c = (r0[j]+r0[j+1]+r1[j]+r1[j+1])/4
            see = c+(c-(o0+o1)/2) if j != 1 else np.array(MIDDLE)
            toward(m, [r0[j], r0[j+1], r1[j+1], r1[j]], FRAME, see)
        for sg in (-1, 1):
            m.join(rivets(i0+t*w*.5*sg, i1+t*w*.5*sg, np.array(MIDDLE)-(i0+i1)/2, .085, .006))
        # foot of the post: a gusset plate
        m.join(P.box(w*2.3, .012, .075, FRAME, .003).moved(face(i0+(i1-i0)*.03, np.array(MIDDLE)*(1, 1, 0)+(0, 0, i0[2])-i0*(1, 1, 1)).dot(rot("x", 90))))

    # walls people bump into
    out = loop(CAB_SILL)
    for (x0, s0), (x1, s1) in zip(out, out[1:]):
        a = math.degrees(math.atan2(s1-s0, x1-x0))
        L = math.hypot(x1-x0, s1-s0)
        mx, my = (x0+x1)/2, Y((s0+s1)/2)
        ship.solid((mx, my, (CAB+SILL_Z)/2), (L, .2, SILL_Z-CAB), rot("z", a))
        ship.solid((mx*.9, Y((s0+s1)/2-(.45 if abs(mx) < 1.3 else 0)), (SILL_Z+ROOF_Z)/2), (L, .15, ROOF_Z-SILL_Z), rot("z", a))
    ship.solid((0, Y(33.4), CEIL+.07), (4.4, 4.0, .1), kind="ceiling")


def headliner(ship):
    m = ship.inside
    # head beam round the top of the windows, then a cove up to the ceiling
    p0, p1 = loop(plan(3.27, .02)), loop(plan(3.27, .10))
    p2, p3 = loop(plan(3.315, .13)), loop(plan(CEIL, .34))
    q = lambda p, z: (p[0], Y(p[1]), z)
    n = len(p0)
    for i in range(n-1):
        toward(m, [q(p0[i], 3.27), q(p0[i+1], 3.27), q(p1[i+1], 3.27), q(p1[i], 3.27)], FRAME, (0, Y(33.6), 0))
        toward(m, [q(p1[i], 3.27), q(p1[i+1], 3.27), q(p2[i+1], 3.315), q(p2[i], 3.315)], FRAME, MIDDLE)
        toward(m, [q(p2[i], 3.315), q(p2[i+1], 3.315), q(p3[i+1], CEIL), q(p3[i], CEIL)], HEAD, MIDDLE)
        a, b = (np.array(q(p1[k], 3.27))*.5+np.array(q(p2[k], 3.315))*.5 for k in (i, i+1))
        m.join(rivets(a, b, np.array(MIDDLE)-(a+b)/2, .08, .006))
    half = [(s, x) for x, s in p3[n//2:]][::-1]
    for (s0, x0), (s1, x1) in zip(half, half[1:]):
        toward(m, [(-x0, Y(s0), CEIL), (x0, Y(s0), CEIL), (x1, Y(s1), CEIL), (-x1, Y(s1), CEIL)], "canvas", (0, Y(33), 0))
    # roof ribs that land on the window posts, and stringers
    roof = plan(CEIL, .11)
    edge = lambda s: float(np.interp(s, [p[0] for p in roof], [p[1] for p in roof]))
    for s in (31.70, 32.35, 33.0, 33.6, 34.17):
        x = edge(s)
        prof = [(-x, 3.26), (-x+.10, 3.262), (-x+.30, 3.318), (x-.30, 3.318), (x-.10, 3.262), (x, 3.26), (x, 3.40), (-x, 3.40)]
        for a, b in zip(prof[:5], prof[1:6]):
            toward(m, [(a[0], Y(s-.032), a[1]), (b[0], Y(s-.032), b[1]), (b[0], Y(s+.032), b[1]), (a[0], Y(s+.032), a[1])], HEAD2, (0, Y(s), 0))
            for sg in (-1, 1):
                toward(m, [(a[0], Y(s+.032*sg), a[1]), (b[0], Y(s+.032*sg), b[1]), (b[0], Y(s+.032*sg), 3.40), (a[0], Y(s+.032*sg), 3.40)], HEAD2, (0, Y(s+5*sg), 3.3))
        m.join(rivets((-x+.32, Y(s-.02), 3.318), (x-.32, Y(s-.02), 3.318), (0, 0, -1), .11, .006, HEAD2))
        if fine():
            for sg in (-1, 1):                              # lightening holes near the ends
                for d in (.36, .46):
                    m.join(P.cyl(.017, .002, BLACK, 12).turned("x", 90).at(sg*(x-d), Y(s-.032), 3.348))
    for x in (-1.12, -.56, .56, 1.12):
        m.join(P.box(.035, 2.5, .03, HEAD2, .006, (x, Y(32.92), CEIL-.013)))
    # cable run on the starboard side, from the overhead panel to the bulkhead
    cols = (pal("#8D8C85", .5), SOFT, pal("#8D8C85", .5), pal("#7A3A26", .6), SOFT)
    for k, c in enumerate(cols):
        x = .72+.034*k
        m.join(P.tube([(.50+.02*k, Y(34.62), 3.33), (x, Y(34.40), 3.296), (x+.10, Y(33.7), 3.296), (x+.10, Y(BACK+.02), 3.296)], .0115 if k != 3 else .007, c, 7, .12))
    for s in (31.70, 32.35, 33.0, 33.6):
        m.join(P.box(.21, .022, .035, FRAME, .003, (.888, Y(s), 3.294)))
    # air pipe on the port side with two swivel nozzles
    m.join(P.tube([(-.98, Y(BACK), 3.285), (-.98, Y(34.04), 3.285), (-.98, Y(34.04), CEIL+.02)], .032, pal("#A8A69B", .5), 12, .05))
    m.join(P.cyl(.052, .010, FRAME, 16, bevel=.003).at(-.98, Y(34.04), CEIL-.010))               # where it goes up through the ceiling
    for s in (32.05, 32.7, 33.35):
        m.join(P.lathe([(.034, -.012), (.039, -.01), (.039, .01), (.034, .012)], DARK, 12).turned("x", 90).at(-.98, Y(s), 3.285))
    for x, s in ((-.98, 33.9), (.98, 33.9)):
        m.join(P.lathe([(.034, 0), (.038, .03), (.024, .05), (.016, .05), (.014, .02)], SOFT, 14).turned("x", 180).at(x, Y(s), 3.27 if x < 0 else 3.30))
    # yellow grab handles either side of the overhead panel
    for sg in (-1, 1):
        x = sg*.86
        m.join(P.tube([(x, Y(34.17), 3.33), (x, Y(34.17), 3.13), (x, Y(34.42), 3.10), (x, Y(34.42), 3.34)], .0135, YELLOW, 10, .035))
        for s in (34.17, 34.42):
            m.join(P.cyl(.028, .012, FRAME, 10).at(x, Y(s), 3.312 if s < 34.3 else 3.345))
    # cabin lamps
    for i, (x, s) in enumerate(((0, 32.68), (0, 33.9))):
        m.join(P.lathe([(.095, 0), (.095, .02), (.08, .028)], FRAME, 24).join(P.lathe([(.08, .028), (.055, .040), (0, .045)], "lightwarm", 20)).turned("x", 180).at(x, Y(s), CEIL))
        ship.lamp(f"light_cockpit_{i+1}", (x, Y(s), CEIL-.16), "#FFD9AE", (.42, .30)[i], 4.0, "cockpit")
    ship.lamp("light_cockpit_dash", (0, Y(34.62), CEIL-.42), "#FFE3BE", .42, 2.6, "cockpit")      # under the lip of the overhead panel, on the dash


# ---------------------------------------------------------------- dash
DASH = [(-1.93, 34.82), (-1.80, 34.95), (-1.40, 35.55), (1.40, 35.55), (1.80, 34.95), (1.93, 34.82)]
FT, FB = (-.005, TOP-.075), (-.150, TOP-.410)       # instrument face: top and bottom as (forward, z)
SCREENS = (("course", -1.185), ("flight", -.78), ("ship", -.375), ("load", .03))
SW, SH = .34, .24


def on_dash(x, v):
    """Panel transform on the dash: x across the ship, v metres down the face."""
    i = next(k for k in range(len(DASH)-1) if x <= DASH[k+1][0]+1e-6)
    a, b = np.array(DASH[i]), np.array(DASH[i+1])
    d = (b-a)/np.linalg.norm(b-a)
    n = np.array((-d[1], d[0]))
    L = math.hypot(FT[0]-FB[0], FT[1]-FB[1])
    f, z = (FT[k]+(FB[k]-FT[k])*v/L for k in (0, 1))
    c = a+(b-a)*(x-a[0])/(b[0]-a[0])+n*f
    down = np.array((*(n*(FB[0]-FT[0])), FB[1]-FT[1]))
    down /= np.linalg.norm(down)
    return face((c[0], Y(c[1]), z), np.cross((*d, 0), -down), -down)


def smooth_path(p, corner, step):
    q = P.tube([(x, s, 0) for x, s in p], .001, "x", 5, corner).v[::5]      # borrow the pipe's rounded corners
    q = np.array(q)[:, :2]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.linspace(0, d[-1], round(d[-1]/step)+1)
    return np.c_[np.interp(t, d, q[:, 0]), np.interp(t, d, q[:, 1])]


def dash(ship):
    m = ship.inside
    # top: from the shield to the window sill
    xs = [-1.93, -1.87, -1.80, -1.70, -1.60, -1.50, -1.40, -1.0, -.6, 0, .6, 1.0, 1.40, 1.50, 1.60, 1.70, 1.80, 1.87, 1.93]
    near = lambda x: float(np.interp(x, [p[0] for p in DASH], [p[1] for p in DASH]))+.03
    top = pal("#7F807A", .85)
    for a, b in zip(xs, xs[1:]):
        toward(m, [(a, Y(near(a)), TOP), (b, Y(near(b)), TOP), (b, Y(max(near(b), dash_far(b))), TOP), (a, Y(max(near(a), dash_far(a))), TOP)], top, (0, 0, 9))
    path = [(x, Y(s)) for x, s in DASH]
    m.join(C.sweep(path, [(.04, TOP), FT, FB, (FB[0]+.004, FB[1]-.03), (.06, FB[1]-.045)], PANEL))
    for a, b in zip(xs, xs[1:]):                             # underside
        toward(m, [(x, Y(s), FB[1]-.045) for x, s in ((a, near(a)), (b, near(b)), (b, max(near(b), dash_far(b))), (a, max(near(a), dash_far(a))))], PANEL2, (0, 0, -9))
    for sg in (-1, 1):                                       # cheeks at the ends
        x, s = DASH[-1]
        toward(m, [(sg*x, Y(s+f), z) for f, z in ((.04, TOP), FT, FB, (.06, FB[1]-.045))], PANEL, (sg*9, Y(33), 1.8))
    # padded glare shield
    sp = smooth_path(DASH, .09, .045)
    rng = np.random.default_rng(4)
    ph = rng.uniform(0, 6, 3)
    wob = lambda i: .0035*(math.sin(i*1.9+ph[0])+.7*math.sin(i*.83+ph[1])+.5*math.sin(i*3.1+ph[2]))
    ring = [(.028+.046*math.cos(a), TOP-.021+.0315*math.sin(a)) for a in np.linspace(0, 2*math.pi, 12, endpoint=False)]
    m.join(C.sweep([(x, Y(s)) for x, s in sp], ring, "leather", True, wob, True))
    m.join(C.sweep([(x, Y(s)) for x, s in sp], [(-.0185, TOP-.0195), (-.0190, TOP-.0225)], C.STITCH))

    # the four screens, turned towards the pilot's eye
    for name, x in SCREENS:
        base = on_dash(x, .172)
        c = base[:3, 3]
        n = base[:3, 2]*.55+(np.array(EYE)-c)/np.linalg.norm(np.array(EYE)-c)*.45
        f = face(c, n, (0, 0, 1))
        sink = min(np.dot(f[:3, 0]*sx*(SW/2+.016)+f[:3, 1]*sy*(SH/2+.016), base[:3, 2]) for sx in (-1, 1) for sy in (-1, 1))
        f[:3, 3] += base[:3, 2]*(.010-sink)                 # so that no corner sinks into the dash
        m.join(P.box(SW+.036, SH+.036, .10, SOFT, .006, (0, 0, -.052)), f)
        for sx, sy, w, h in ((0, SH/2+.008, SW+.036, .016), (0, -SH/2-.008, SW+.036, .016), (SW/2+.008, 0, .016, SH), (-SW/2-.008, 0, .016, SH)):
            m.join(P.box(w, h, .010, PANEL2, .002, (sx, sy, .001)), f)
        m.join(C.screws(SW+.018, SH+.018, .0038).at(z=.006), f)
        p = ship.part(f"screen_{name}", tuple(f[:3, 3]), where="inside")
        flat = f.copy()
        flat[:3, 3] = 0
        q = Mesh().add([(-SW/2, -SH/2, 0), (SW/2, -SH/2, 0), (SW/2, SH/2, 0), (-SW/2, SH/2, 0)], [(0, 1, 2, 3)], "screen", [(0, 0), (1, 0), (1, 1), (0, 1)])
        p.join(q, flat)
        ship.screen(f"screen_{name}", p, (SW, SH))
        m.join(C.tag(dict(course="COURSE", flight="FLIGHT", ship="SHIP", load="LOAD")[name], .012), on_dash(x-.135, .345))
        for k in range(6):
            m.join(C.button(SOFT, .016, .008), on_dash(x-.075+k*.03, .345))
        m.join(C.pip("lightgreen", .003), on_dash(x+.125, .345))

    def put(x, v, *meshes):
        t = on_dash(x, v)
        for q in meshes:
            m.join(q, t)
    # clock and master lamps between the load screen and the gauges
    put(.30, .085, C.subpanel(.10, .10), C.gauge(.034, 130, RED, 12).at(z=.006))
    put(.30, .21, C.subpanel(.10, .11, title="WARN"))
    for i, c in enumerate(("lightamber", RED, pal("#3C4A3E", .4), pal("#5A4A2A", .4), pal("#3C4A3E", .4), pal("#5A4A2A", .4))):
        put(.275+(i % 2)*.05, .202+(i//2)*.024, P.box(.040, .016, .005, c, .001, (0, 0, .008)))
    # gauge block
    put(.60, .180, C.subpanel(.43, .285))
    put(.60, .180, C.outline(.40, .255, C.INK, .0014, .0075))
    for r in range(3):
        for c in range(4):
            put(.60+(c-1.5)*.098, .097+r*.083, C.gauge(.031, 60-37*((r*5+c*3) % 7), YELLOW if (r+c) % 3 == 0 else None, 7).at(z=.006))
    # radio stack in front of the copilot
    for k, t in enumerate(("RADIO 1", "RADIO 2", "BEACON")):
        put(1.0, .075+k*.098, C.subpanel(.30, .088, title=t), P.box(.13, .036, .003, C.DIAL, 0, (-.03, -.012, .0075)), C.knob(.015).at(.105, -.010, .006), C.knob(.009, .012).at(-.122, -.010, .006))
        for j in range(5):
            put(1.0, .075+k*.098, C.plate(.010, .018, pal("#D9893A", .5), -.075+j*.020, -.012, .0095))
    # standby horizon and copilot dials
    put(1.275, .110, C.subpanel(.21, .15), C.gauge(.052, 0, None, 13).at(-.035, 0, .006), C.knob(.010).at(.07, -.045, .006), C.gauge(.021, 70, RED, 6).at(.066, .03, .006))
    put(1.275, .110, P.lathe([(.045, .0115), (0, .0115)], pal("#7A5A3A", .6), 20, arc=180).turned("z", 180).at(-.035, 0, 0))
    put(1.275, .270, C.subpanel(.21, .13, title="TRIM"))
    for j in range(4):
        put(1.205+j*.047, .270, C.toggle(j % 2 == 0).at(z=.006))
        put(1.205+j*.047, .303, C.pip("lightgreen" if j == 0 else pal("#33402F", .4), .0035).at(z=.006))
    # round gauges far left, and the same far right
    for sg in (-1, 1):
        for (x, v, r, n) in ((1.462, .105, .054, 35), (1.540, .105, .054, -60), (1.618, .105, .054, 160), (1.462, .250, .054, 100), (1.540, .250, .054, -20),
                             (1.618, .250, .054, 70), (1.835, .100, .040, 10), (1.893, .100, .030, 80), (1.835, .225, .040, -95), (1.893, .225, .030, 40)):
            put(sg*x, v, C.gauge(r, n*sg+15, RED if n > 50 else None, 11))
        for x, v, w in ((1.695, .105, "FUEL FLOW"), (1.695, .245, "PUMPS")):
            put(sg*x, v, C.subpanel(.11, .115, title=w))
            for j in range(3):
                put(sg*x+(j-1)*.017, v+.008, C.toggle(j != 1).at(z=.006))
                put(sg*x+(j-1)*.017, v+.038, C.pip("lightgreen" if j == 0 else pal("#33402F", .4), .0035).at(z=.006))
        for x, v, w in ((1.50, .325, ("AIR SPEED", "CABIN AIR")), (1.862, .295, ("HEAT", "OIL"))):
            put(sg*x, v, C.tag(w[sg > 0], .008))
        for x in (1.44, 1.58, 1.68):
            put(sg*x, .335, C.knob(.010, .012))
    # screws along the top and bottom of the face
    for x in np.arange(-1.3, 1.31, .1857):
        put(x, .359, C.screws(0, 0, .004))

    # things on the dash. Nothing here is higher than the sill in front of a seat
    for sg, x, h in ((-1, -.36, .135), (1, .36, .135)):
        m.join(C.cooler(h).turned("z", sg*16).at(x, Y(35.82), TOP))
    m.join(P.cyl(.032, .020, SOFT, 14, bevel=.004).join(P.lathe([(.024, .02), (.036, .035), (.040, .055), (.034, .078), (.016, .090), (0, .092)], pal("#15181A", .15), 18)).join(P.lathe([(.041, .046), (.043, .052), (.041, .058)], STEEL, 18)).at(0, Y(35.80), TOP))
    m.join(C.mug(WHITE).turned("z", 150).at(-1.20, Y(35.68), TOP))
    m.join(C.mug(pal("#2F6E86", .4)).turned("z", 20).at(.17, Y(35.78), TOP))
    m.join(C.sheets("licence", 3, 8).turned("z", 6).at(-.78, Y(35.82), TOP))
    m.join(C.sheets("burn_log", 2, 3).turned("z", -20).at(.74, Y(35.82), TOP))
    m.join(P.box(.24, .17, .022, C.FOLDER, .003).turned("z", -30).at(1.06, Y(35.70), TOP+.011)).join(P.box(.225, .155, .016, PAPER, .001).turned("z", -30).at(1.062, Y(35.697), TOP+.0115))
    for x in (-1.0, 1.0):                                    # air slots along the glass
        s = dash_far(x)-.065
        t = chain(T(x, Y(s), TOP), rot("z", 30 if x < 0 else -30))
        m.join(P.box(.42, .045, .004, SOFT, 0, (0, 0, .002)), t)
        for k in range(12):
            m.join(P.box(.006, .038, .006, FRAME, 0, (-.19+k*.0345, 0, .003)), t)

    # knee panel, footwell and pedals
    for sg in (-1, 1):
        x0 = sg*abs(PILOT_X)
        m.join(P.box(.44, .02, .20, SHELL, .005).turned("x", -28).at(x0, Y(35.66), 1.42))
        for k in (-1, 1):
            ped = P.box(.095, .016, .15, "darkmetal", .004).join(P.box(.085, .006, .02, STEEL, 0, (0, -.010, .045))).join(P.box(.085, .006, .02, STEEL, 0, (0, -.010, 0))).join(P.box(.085, .006, .02, STEEL, 0, (0, -.010, -.045)))
            m.join(ped.turned("x", -32).at(x0+k*.10, Y(35.62), CAB+.17))
            m.join(P.tube([(x0+k*.10, Y(35.64), CAB+.17), (x0+k*.10, Y(35.80), CAB+.20), (x0+k*.10, Y(35.80), CAB+.40)], .011, STEEL, 7, .05))
        m.join(P.rod((x0-.22, Y(35.80), CAB+.40), (x0+.22, Y(35.80), CAB+.40), .016, "darkmetal"))
        m.join(P.box(.42, .34, .008, "rubber", 0, (x0, Y(35.40), CAB+.004)))
        for k in range(7):
            m.join(P.box(.40, .014, .005, SOFT, 0, (x0, Y(35.27+k*.044), CAB+.010)))
        m.join(P.rod((x0-.18, Y(35.29), CAB+.055), (x0+.18, Y(35.29), CAB+.055), .012, STEEL))
        for k in (-1, 1):
            m.join(P.box(.02, .03, .05, DARK, 0, (x0+k*.17, Y(35.29), CAB+.027)))
        m.join(P.tube([(sg*1.3, Y(35.62), 1.52), (sg*1.24, Y(35.68), 1.40), (sg*1.05, Y(35.74), 1.25)], .014, SOFT, 6, .05))
    ship.solid((0, Y(35.65), (CAB+TOP)/2), (3.0, .5, TOP-CAB))
    for sg in (-1, 1):
        ship.solid((sg*1.72, Y(35.28), (CAB+TOP)/2), (.80, .30, TOP-CAB), rot("z", -56.3*sg))


# ---------------------------------------------------------------- centre console
A_, F_ = (34.33, 1.545), (35.41, 1.535)            # aft and forward edge of the sloped top (s, z)


def console(ship, use):
    m = ship.inside
    W = .205
    body = pal("#A4A196", .6)
    m.join(slabx([(34.33, CAB), (35.60, CAB), (35.60, 1.48), (35.41, 1.52), (34.33, 1.53)], -W, W, body))
    m.join(slabx([(33.92, CAB+.04), (34.33, CAB+.04), (34.33, 1.485), (33.97, 1.485), (33.92, 1.455)], -W-.02, W+.02, body))
    m.join(P.box(2*W+.08, .5, .04, DARK, .004, (0, Y(34.14), CAB+.02)))
    for sg in (-1, 1):                                       # seams and rivets on the sides, map slot
        m.join(rivets((sg*W, Y(34.40), 1.50), (sg*W, Y(35.30), 1.50), (sg, 0, 0), .08, .006, body))
        m.join(rivets((sg*W, Y(34.40), CAB+.05), (sg*W, Y(35.30), CAB+.05), (sg, 0, 0), .08, .006, body))
        m.join(P.box(.006, .30, .16, C.SHELL, .002, (sg*(W+.022), Y(34.14), 1.30))).join(P.box(.004, .04, .012, RED, 0, (sg*(W+.027), Y(34.14), 1.35)))
    m.join(P.box(.34, .008, .20, C.SHELL, .003, (0, Y(33.92), 1.30))).join(P.box(.09, .016, .018, RED, .003, (0, Y(33.913), 1.365)))
    m.join(rivets((-.19, Y(33.92), 1.43), (.19, Y(33.92), 1.43), (0, -1, 0), .06, .005, body))

    d = np.array((0, F_[0]-A_[0], F_[1]-A_[1]))
    L = np.linalg.norm(d)
    top = face((0, Y((A_[0]+F_[0])/2), (A_[1]+F_[1])/2), (0, -d[2], d[1]), d/L)
    put = lambda x, y, *q: [m.join(k, chain(top, T(x, y, .006))) for k in q]
    at = lambda x, y, z=.02: tuple((top @ np.array((x, y, z, 1)))[:3])
    m.join(P.box(2*W+.006, L, .022, PANEL, .003, (0, 0, -.005)), top)
    m.join(C.outline(2*W-.02, L-.03, C.INK, .0014, .0065), top).join(C.screws(2*W-.012, L-.04, .0045).at(z=.006), top)

    # four levers, one per engine
    for k in range(4):
        x = -.129+.086*k
        put(x, .10, P.box(.017, .25, .0015, BLACK, 0, (0, 0, .0006)), C.outline(.032, .27, C.INK, .0012, .001))
        for j in range(6):
            put(x, .10, C.plate(.010, .0014, C.INK, .021, -.11+j*.044, .001))
        put(x, -.052, label(str(k+1), .013))
        piv = at(x, .10, -.05)
        lev = ship.part(f"lever_{k+1}", piv, where="inside")
        tint = YELLOW if k in (0, 3) else SOFT
        arm = P.box(.008, .020, .215, STEEL, .002, (0, 0, .1125))
        arm.join(P.cyl(.019, .056, tint, 14, bevel=.005).turned("y", 90).at(-.028, 0, .222))
        for j in range(3):
            arm.join(P.lathe([(.0195, -.003), (.0207, 0), (.0195, .003)], tint, 14).turned("y", 90).at(-.014+j*.014, 0, .222))
        arm.join(P.cyl(.005, .004, RED, 8).turned("y", 90).at(.027, 0, .222))
        lev.join(arm.turned("x", 24))
        ship.moves(lev, f"lever_{k+1}", turn=-48, axis="x")
    put(0, .247, label("ENGINE POWER", .014))
    put(0, .345, C.subpanel(.375, .13, title="CROSS FEED"))
    for k in range(5):
        put(-.14+.07*k, .335, C.toggle(k in (0, 4), h=.02).at(z=.006), C.pip("lightgreen" if k in (0, 4) else pal("#33402F", .4), .0035).at(0, -.030, .006))
    for k in range(3):
        put(-.10+.10*k, .445, C.knob(.014))
    # start row
    put(0, -0.215, C.subpanel(.375, .085, title=None))
    for k in range(4):
        put(-.139+.062*k, -0.208, C.guard(RED, k == 1).at(z=.006), C.pip("lightgreen" if k < 2 else pal("#33402F", .4), .004).at(0, -.028, .006))
    put(.133, -0.208, C.knob(.017, .02, RED).at(z=.006))
    put(.133, -0.242, label("START", .010, z=.0075))
    put(-.03, -0.270, C.tag("ENGINES", .017))
    use("engines", at(-.045, -.21), (0, 0, 1))
    # flight mode knob and autoland button
    put(-.115, -0.355, C.subpanel(.15, .125))
    put(-.115, -0.352, C.knob(.026, .028).at(z=.006))
    for a, t in ((60, "LAND"), (0, "FLY"), (-60, "DOCK")):
        r = math.radians(a)
        put(-.115-.052*math.sin(r), -.352+.043*math.cos(r), label(t, .012, z=.0075))
    put(-.115, -0.435, C.tag("MODE", .017))
    use("mode", at(-.115, -.352), (0, 0, 1))
    put(.115, -0.355, C.subpanel(.15, .125))
    put(.115, -0.348, P.box(.062, .042, .010, DARK, .002, (0, 0, .010)), P.box(.050, .032, .012, pal("#3F7F52", .4), .003, (0, 0, .018)), label("LAND", .012, pal("#EDE8DA", .6), 0, 0, .0245))
    put(.068, -0.395, C.pip("lightamber", .004).at(z=.006))
    put(.115, -0.435, C.tag("AUTOLAND", .017))
    use("autoland", at(.115, -.348), (0, 0, 1))
    for k in range(5):
        put(-.15+.075*k, -0.482, C.toggle(k in (1, 2), h=.022))
    for sg in (-1, 1):                                       # trim wheels on both sides
        w = P.lathe([(.055, -.016), (.095, -.016), (.100, -.010), (.100, .010), (.095, .016), (.055, .016)], SOFT, 28)
        for j in range(14):
            w.join(P.box(.010, .034, .006, WHITE if j == 0 else EDGE, 0).at(0, 0, .1).moved(chain(rot("z", j*360/14), rot("y", 90))))
        w.join(P.lathe([(0, -.012), (.055, -.012)], EDGE, 16).flipped()).join(P.lathe([(.055, .012), (0, .012)], EDGE, 16))
        m.join(w.turned("y", 90).at(sg*(W+.022), Y(34.98), 1.49))
    # cup holder, mug, clipboard
    m.join(C.cup_ring(.047).at(-.115, Y(34.10), 1.485)).join(C.mug(WHITE, .041, .10).turned("z", 160).at(-.115, Y(34.10), 1.492))
    m.join(C.clipboard("call_signs").turned("z", -13).at(.095, Y(34.15), 1.485))
    ship.solid((0, Y(34.72), (CAB+1.6)/2), (.45, 1.6, 1.6-CAB), kind="furniture")


# ---------------------------------------------------------------- overhead panel
def overhead(ship, use):
    m = ship.inside
    a, f, W = (34.36, 3.315), (34.98, 2.935), .66
    m.join(slabx([a, f, (35.05, 2.955), (35.07, 3.39), (34.36, 3.39)], -W, W, PANEL2, PANEL2))
    d = np.array((0, a[0]-f[0], a[1]-f[1]))
    L = np.linalg.norm(d)
    n = np.array((0, -(a[1]-f[1]), -(f[0]-a[0])))
    top = face((0, Y((a[0]+f[0])/2), (a[1]+f[1])/2), n, d)
    m.join(P.box(2*W-.01, L-.01, .012, PANEL, .004, (0, 0, .004)), top)
    # rolled rim
    m.join(P.tube([(-W, -L/2, .004), (W, -L/2, .004), (W, L/2, .004), (-W, L/2, .004), (-W, -L/2, .004)], .011, EDGE, 6, .03), top)
    put = lambda x, y, *q: [m.join(k, chain(top, T(x, y, .010))) for k in q]
    at = lambda x, y: tuple((top @ np.array((x, y, .03, 1)))[:3])
    m.join(C.screws(2*W-.05, L-.05, .006).at(z=.010), top).join(C.screws(2*W-.05, 0, .006).at(z=.010), top)
    # rows, top (aft) to bottom (forward)
    for k in range(15):
        put(-.56+.08*k, .305, C.toggle(k % 4 != 1), C.plate(.022, .0025, C.INK, 0, -.024))
    for x, w, t in ((-.31, .60, "CABIN"), (.31, .60, "FUEL")):
        put(x, .165, C.outline(w, .185), label(t, .017, x=-w/2+.055, y=.078))
        for r in range(2):
            for k in range(7):
                px, py = x-w/2+.06+k*.08, .190-r*.075
                if r == 1 and (k == 3) == (x < 0) and k in (3, 5):
                    put(px, py, C.guard(RED))
                else:
                    put(px, py, C.toggle((k+r) % 3 != 0), C.plate(.022, .0025, C.INK, 0, -.024))
    for k in range(16):                                      # fuses
        put(-.5625+.075*k, .040, P.cyl(.009, .010, SOFT, 8), C.plate(.008, .0018, C.INK, 0, 0, .0106))
    put(0, .012, C.plate(1.22, .0016, C.INK))
    # the three switches people use here
    put(-.42, -.075, C.subpanel(.36, .135))                  # main power: a big throw switch
    put(-.51, -.072, P.box(.075, .10, .014, DARK, .003, (0, 0, .012)), P.box(.034, .030, .050, RED, .006).turned("x", -24).at(0, .012, .036), label("ON", .014, x=.056, y=.032, z=.0075), label("OFF", .014, x=.058, y=-.034, z=.0075))
    put(-.345, -.045, C.tag("POWER", .024).at(z=.006))
    for k in range(4):
        put(-.41+.037*k, -.098, C.pip(("lightgreen", "lightgreen", "lightamber", pal("#33402F", .4))[k], .005).at(z=.006))
    use("power", at(-.51, -.072), n)
    put(0, -.075, C.subpanel(.40, .135))                     # lights: five fat rockers
    for k, t in enumerate(("CAB", "HOLD", "NAV", "LAND")):
        put(-.135+.09*k, -.082, P.box(.040, .054, .008, DARK, .002, (0, 0, .009)), P.box(.030, .044, .012, WHITE, .004).turned("x", 12 if k != 3 else -12).at(0, 0, .015), label(t, .013, y=-.046, z=.0075))
    put(0, -.028, C.tag("LIGHTS", .022).at(z=.006))
    use("lights", at(0, -.082), n)
    put(.42, -.075, C.subpanel(.36, .135))                   # heat panels: two guarded levers
    for k, t in enumerate(("OPEN", "SHUT")):
        put(.32+.09*k, -.080, C.guard(YELLOW, k == 0).at(z=.006), label(t, .013, y=-.037, z=.0075))
    put(.51, -.080, C.gauge(.030, -30, YELLOW, 7).at(z=.006))
    put(.385, -.028, C.tag("HEAT PANELS", .019).at(z=.006))
    use("panels", at(.365, -.080), n)
    # lowest rows: buttons, then status lamps along the edge
    for k in range(18):
        put(-.5525+.065*k, -.205, C.button(PANEL2 if k % 5 else pal("#7C7768", .6), .036, .020))
    for k in range(11):
        put(-.55+.11*k, -.255, C.toggle(k % 3 == 0))
    for k in range(13):
        c = {3: "lightred", 5: "lightgreen", 9: "lightgreen", 11: "lightamber"}.get(k, SOFT)
        put(-.57+.095*k, -.312, P.box(.036, .014, .008, c, .002, (0, 0, .004)))
    ship.solid((0, Y(34.72), 3.2), (2*W, .7, .4), kind="ceiling")


# ---------------------------------------------------------------- side consoles
SC0, SC1, SCX, SCZ = 33.72, 34.80, 1.75, 1.705      # a person has to fit between these and the seats


def side_consoles(ship, use):
    m = ship.inside
    body = pal("#A4A196", .6)
    for sg in (-1, 1):
        pts = [(SCX, SC0), (wall_x(SC0, SCZ)-.015, SC0), (wall_x(34.3, SCZ)-.015, 34.3), (wall_x(34.65, SCZ)-.015, 34.65), (wall_x(SC1, SCZ)-.015, SC1), (SCX, SC1)]
        q = P.slab([(x, Y(s)) for x, s in pts], CAB+.06, SCZ, body).join(P.slab([(x-.012 if x == SCX else x, Y(s)) for x, s in pts], SCZ, SCZ+.016, PANEL))
        q.join(P.box(.02, SC1-SC0, .10, DARK, 0, (SCX+.03, Y((SC0+SC1)/2), CAB+.05)))
        for k in range(3):
            c = SC0+.18+k*.34
            q.join(P.box(.010, .30, .36, SHELL, .003, (SCX-.004, Y(c), 1.46))).join(P.box(.02, .09, .018, RED, .004, (SCX-.014, Y(c), 1.60)))
        q.join(rivets((SCX, Y(SC0+.03), SCZ-.025), (SCX, Y(SC1-.03), SCZ-.025), (-1, 0, 0), .07, .005, body))
        q.join(P.box(.06, SC1-SC0-.25, .035, "leather", .012, (SCX+.018, Y(SC0+.42), SCZ+.030)))       # elbow pad
        m.join(q if sg > 0 else q.mirrored())
        x = (SCX+wall_x(34.2))/2
        ship.solid((sg*x, Y((SC0+SC1)/2), (CAB+SCZ)/2), (2*(x-SCX)+.02, SC1-SC0, SCZ-CAB), kind="furniture")

    z = SCZ+.016
    def P_(x, s, turn=0):
        return chain(T(x, Y(s), z), rot("z", turn))
    # port: gear, doors, lift, nose. Lettering stands upright for a pilot looking left
    def panel(s, w, word, low=False):
        t = P_(-1.900, s, 90)
        m.join(C.subpanel(w, .27), t).join(C.tag(word, .021).at(0, -.110 if low else .108, .006), t)
        return lambda x, y, *q: [m.join(k, chain(t, T(x, y, .006))) for k in q]
    put = panel(34.655, .23, "GEAR", True)
    put(-.005, .010, P.box(.17, .024, .003, BLACK, 0, (0, 0, .0015)))
    put(-.068, .038, label("DOWN", .013)), put(.080, .038, label("UP", .013))
    for k in range(3):
        put(-.045+k*.045, -.068, C.pip("lightgreen", .0065))
    gx = -1.900-.010
    piv = (gx, Y(34.65), z-.03)
    g = ship.part("switch_gear", piv, where="inside")
    arm = P.box(.012, .018, .16, STEEL, .002, (0, 0, .080))
    arm.join(P.lathe([(.010, -.015), (.034, -.015), (.040, -.008), (.040, .008), (.034, .015), (.010, .015)], "rubber", 20).turned("y", 90).at(0, 0, .175))
    for s_ in (-1, 1):
        arm.join(P.cyl(.019, .003, STEEL, 12).turned("y", 90*s_).at(s_*.012, 0, .175))
    g.join(arm.turned("x", -24))
    ship.moves(g, "gear", turn=48, axis="x")
    use("gear", (gx, Y(34.69), z+.13), (.5, -.3, .8))

    put = panel(34.405, .235, "DOORS")
    for r, row in enumerate(("SIDE", "CARGO", "LOCK")):
        x = -.072+r*.072
        put(x, -.100, label(row, .012)), put(x, -.045, C.toggle(r != 1, h=.034)), put(x, .015, C.toggle(False, h=.034)), put(x, .062, C.pip("lightgreen" if r else "lightred", .0065))
    use("doors", (-1.900, Y(34.405), z+.02), (.3, 0, 1))
    put = panel(34.155, .235, "LIFT")                        # hold lift: rocker with arrows
    put(-.035, -.015, P.box(.070, .13, .014, DARK, .003, (0, 0, .006)))
    for sgn in (1, -1):
        put(-.035, -.015+sgn*.031, P.box(.054, .054, .014, YELLOW, .004).turned("x", 8*sgn).at(0, 0, .016),
            Mesh().add([(-.014, -.010*sgn, 0), (.014, -.010*sgn, 0), (0, .013*sgn, 0)], [(0, 1, 2) if sgn > 0 else (1, 0, 2)], BLACK).turned("x", 8*sgn).at(0, 0, .0238))
    put(.068, .010, C.guard(RED)), put(.068, -.032, label("STOP", .012)), put(-.035, -.105, label("HOLD", .012))
    use("lift", (-1.915, Y(34.12), z+.02), (.3, 0, 1))
    put = panel(33.905, .235, "NOSE", True)                        # docking nose: striped pull handle
    put(0, .020, P.cyl(.030, .010, DARK, 14), P.cyl(.009, .06, STEEL, 8).at(0, 0, .006), P.box(.135, .028, .028, YELLOW, .006, (0, 0, .074)))
    for k in range(3):
        put(-.040+k*.040, .020, P.box(.015, .0295, .0295, BLACK, .006, (0, 0, .074)))
    put(0, -.076, label("PULL TO OPEN", .010))
    use("nose", (-1.915, Y(33.905), z+.08), (.3, 0, 1))
    # radio handset on the wall by the pilot's window
    def wall(s, zz, out=.004):
        a, b = (np.array((-wall_x(k, zz), Y(k), zz)) for k in (s-.05, s+.05))
        n = np.array((b[1]-a[1], -(b[0]-a[0]), 0))
        return chain(face((a+b)/2, n), T(0, 0, out))
    t = wall(34.12, 1.835)
    m.join(P.box(.27, .10, .016, EDGE, .004, (0, 0, .008)), t).join(C.handset().turned("z", 90), chain(t, T(0, 0, .014)))
    for k in (-1, 1):
        m.join(P.box(.012, .066, .030, STEEL, .003, (k*.044, 0, .031)), t)
    t2 = wall(34.42, 1.850)
    m.join(C.tag("TOWER", .021), t2).join(C.pip("lightgreen", .0055).at(0, -.035, 0), t2)
    a, b = (t @ np.array((-.10, -.01, .035, 1)))[:3], (wall(33.70, 1.80) @ np.array((0, 0, .03, 1)))[:3]
    m.join(C.coil(a, b, sag=.05)).join(P.box(.05, .05, .035, DARK, .004, (0, 0, .015)), wall(33.70, 1.80))
    use("tower", tuple((t @ np.array((0, 0, .05, 1)))[:3]), (1, 0, 0))

    # starboard: spare radio rows, headset, flask and papers
    t = P_(1.915, 34.55)
    m.join(C.subpanel(.25, .20, title="CABIN AIR"), t)
    for k in range(4):
        m.join(C.toggle(k != 2).at(-.08+k*.053, .025, .006), t).join(C.knob(.012).at(-.08+k*.053, -.045, .006), t)
    t = P_(1.915, 34.28)
    m.join(C.subpanel(.25, .20, title="CARGO"), t)
    for k in range(3):
        m.join(C.gauge(.030, 50-60*k, None, 7).at(-.077+k*.077, .012, .006), t).join(C.toggle(k == 1).at(-.077+k*.077, -.06, .006), t)
    m.join(P.cyl(.042, .19, GREEN, 18, bevel=.006).join(P.cyl(.036, .055, STEEL, 18, bevel=.004).at(z=.19)).at(2.02, Y(33.86), z))
    m.join(C.sheets("radio_log", 3, 12).turned("z", 12).at(1.885, Y(33.98), z))
    # headset: band, two cups, microphone, hung on a hook under the sill
    for sg, s in ((1, 34.10),):
        x = wall_x(s, 1.86)-.03
        a = np.linspace(0, math.pi, 13)
        m.join(P.tube([(x-.012, Y(s)+.085*math.cos(q), 1.80+.085*math.sin(q)) for q in a], .008, SOFT, 6))
        for k in (-1, 1):
            m.join(C.pillow(.034, .062, .080, "leather", .6, 12, 7).at(x-.012, Y(s+k*.075), 1.785))
        m.join(P.tube([(x-.03, Y(s+.075), 1.78), (x-.06, Y(s+.04), 1.745), (x-.06, Y(s), 1.735)], .003, SOFT, 5, .02))
        m.join(P.box(.06, .02, .02, STEEL, .003, (x+.005, Y(s), 1.877)))


# ---------------------------------------------------------------- sticks and seats
def sticks(ship):
    for sg, who in ((-1, "pilot"), (1, "copilot")):
        x = sg*abs(PILOT_X)
        base = (x, Y(35.14), CAB+.05)
        p = ship.part(f"stick_pitch_{who}", base, where="inside")
        head = np.array((0, Y(35.04)-base[1], 1.665-base[2]))
        p.join(P.tube([(0, 0, 0), (0, .02, .30), tuple(head+(0, .015, -.02))], .021, "darkmetal", 10, .12))
        p.join(P.lathe([(.055, -.02), (.05, .02), (.038, .05), (.045, .06), (.030, .09), (.022, .10)], "rubber", 16))
        p.join(P.box(.075, .10, .07, DARK, .01).at(*head))
        ship.moves(p, "stick_pitch", turn=-14, axis="x", rest=.5)
        r = ship.part(f"stick_roll_{who}", tuple(np.add(base, head)), p.name, where="inside")
        r.join(P.cyl(.030, .022, DARK, 14).turned("x", 90).at(0, -.05, 0))
        for k in (-1, 1):                                    # ram's horn grips
            r.join(P.tube([(0, -.075, -.004), (k*.075, -.078, -.012), (k*.135, -.085, .010), (k*.146, -.090, .085)], .0125, SOFT, 8, .04))
            r.join(C.pillow(.036, .040, .092, "leather", .6, 12, 7).turned("y", 6*k).at(k*.146, -.090, .062))
            r.join(P.cyl(.006, .006, RED if k < 0 else YELLOW, 8).at(k*.150, -.088, .107))
        r.join(P.box(.085, .034, .050, DARK, .008, (0, -.072, 0))).join(label("DRAY & SONS", .007).turned("x", 90).at(0, -.0895, 0))
        ship.moves(r, "stick_roll", turn=100, axis="y", rest=.5)
        ship.inside.join(P.box(.17, .17, .05, DARK, .008, (x, base[1], CAB+.025)))


def seats(ship):
    m = ship.inside
    for name, sg, role in (("seat_pilot", -1, "pilot"), ("seat_copilot", 1, "copilot")):
        x = sg*abs(PILOT_X)
        m.join(C.pilot_seat(3 if sg < 0 else 9).at(x, Y(PILOT_S), CAB))
        ship.seat(name, (x, Y(PILOT_S), CAB+.52), (x, EYE[1], EYE[2]), role)
        ship.solid((x, Y(PILOT_S-.02), CAB+.38), (.52, .56, .76), kind="furniture")
        ship.solid((x, Y(PILOT_S-.32), CAB+.75), (.52, .20, 1.45), kind="furniture")
    x = -1.27
    m.join(C.jump_seat().at(x, Y(BACK), CAB))
    ship.seat("seat_jump", (x, Y(BACK+.24), CAB+.52), (x, Y(BACK+.30), CAB+1.24), "passenger")
    ship.solid((x, Y(BACK+.21), CAB+.25), (.44, .42, .5), kind="furniture")


# ---------------------------------------------------------------- back of the cab
def back(ship):
    m = ship.inside
    s, D, H = BACK, .68, 3.20                                # half width and top of the way in
    zs = [CAB, 1.55, SILL_Z, 2.45, 2.95, H, CEIL+.03]
    def wx(z):
        if z <= SILL_Z:
            return wall_x(s, z)+.01
        return float(plan(z, .02)[0][1])
    ahead = (0, Y(34), 2.2)
    for a, b in zip(zs, zs[1:]):
        for sg in (-1, 1):
            i = D if b <= H else 0
            toward(m, [(sg*i, Y(s), a), (sg*wx(a), Y(s), a), (sg*wx(b), Y(s), b), (sg*i, Y(s), b)], "lining", ahead)
    for sg in (-1, 1):                                       # reveal back to the partition
        toward(m, [(sg*D, Y(31.395), CAB), (sg*D, Y(s), CAB), (sg*D, Y(s), H), (sg*D, Y(31.395), H)], "lining", (0, Y(31.5), 2))
        m.join(P.box(.05, .03, H-CAB+.05, FRAME, .006, (sg*(D+.012), Y(s+.012), (H+CAB)/2+.02)))
        m.join(rivets((sg*(D+.012), Y(s+.027), CAB+.05), (sg*(D+.012), Y(s+.027), H), (0, 1, 0), .10, .006))
    toward(m, [(-D, Y(31.395), H), (D, Y(31.395), H), (D, Y(s), H), (-D, Y(s), H)], "lining", (0, Y(31.5), 2))
    m.join(P.box(2*D+.07, .03, .05, FRAME, .006, (0, Y(s+.012), H+.012)))
    m.join(P.handle(.34, YELLOW, .014).moved(face((-D-.13, Y(s), 2.35), (0, 1, 0), (1, 0, 0))))
    for sg in (-1, 1):
        ship.solid((sg*(D+1.0), Y(31.5), (CAB+CEIL)/2), (2.0, .22, CEIL-CAB))
    ship.solid((0, Y(31.5), (H+CEIL)/2+.02), (2*D, .22, CEIL-H))
    m.join(label("117", .07, C.FOLDER), face((-1.27, Y(s+.001), 2.72), (0, 1, 0)))

    # starboard: tall locker with breaker rows and a fire bottle
    x0, x1, d = .92, 1.72, .30
    c = (x0+x1)/2
    m.join(P.box(x1-x0, d, 1.92, CREAM, .010, (c, Y(s+d/2), CAB+.06+.96))).join(P.box(x1-x0-.04, d-.03, .06, DARK, 0, (c, Y(s+d/2), CAB+.03)))
    f = face((c, Y(s+d), 0), (0, 1, 0))
    for z, h in ((1.60, .70), ):
        m.join(P.box(x1-x0-.05, h, .014, CREAM, .005, (0, z, .006)), f).join(P.box(.10, .022, .026, RED, .005, (-.28, z+.24, .024)), f)
        m.join(label("SUITS AND ROPE", .034, C.FOLDER, 0, z+.10, .014), f)
    m.join(printed("tern", "approach", hold="tape", curl=.008).turned("x", -90), f @ np.array([[1, 0, 0, 0], [0, 1, 0, 1.50], [0, 0, 1, .0131], [0, 0, 0, 1.0]]))
    m.join(P.box(x1-x0-.05, .50, .012, PANEL, .004, (0, 2.27, .004)), f).join(C.screws(x1-x0-.09, .46, .006).at(0, 2.27, .010), f)
    for r in range(4):
        m.join(C.outline(.66, .092, C.INK, .0014, .0112).at(0, 2.435-.108*r, 0), f)
        for k in range(11):
            m.join(P.cyl(.0095, .014, SOFT if (r*7+k*3) % 10 else RED, 8).at(-.29+k*.058, 2.443-.108*r, .010), f).join(C.plate(.026, .003, C.INK, -.29+k*.058, 2.413-.108*r, .0112), f)
    m.join(P.box(x1-x0-.05, .40, .014, CREAM, .005, (0, 2.78, .006)), f).join(P.box(.10, .022, .026, RED, .005, (-.28, 2.64, .024)), f).join(label("PAPERS", .034, C.FOLDER, 0, 2.78, .014), f)
    ship.solid((c, Y(s+d/2), CAB+1.0), (x1-x0, d, 2.0), kind="furniture")
    m.join(P.extinguisher().turned("z", 180).at(-.90, Y(s+.085), CAB+.12)).join(P.box(.17, .16, .03, FRAME, .004, (-.90, Y(s+.09), CAB+.105))).join(P.box(.165, .02, .02, STEEL, 0, (-.90, Y(s+.175), CAB+.42)))

    # low cupboards under the side windows
    a0, a1, xi = s+.02, 33.50, 1.90
    for sg in (-1, 1):
        zt = 1.885
        ss = [a0, 32.3, 32.9, a1]
        q = P.slab([(xi, Y(a0))]+[(wall_x(k, zt)-.015, Y(k)) for k in ss]+[(xi, Y(a1))], CAB+.07, zt, CREAM)
        q.join(P.slab([(xi-.025, Y(a0))]+[(wall_x(k, zt)-.015, Y(k)) for k in ss]+[(xi-.025, Y(a1+.012))], zt, zt+.022, "wood" if sg > 0 else pal("#7D7E78", .6)))
        q.join(P.box(.02, a1-a0, .10, DARK, 0, (xi+.04, Y((a0+a1)/2), CAB+.05)))
        b0 = a0+(.30 if sg > 0 else 0)                       # to starboard the tall locker stands before the first of it
        if sg > 0:
            q.join(P.box(.014, b0-a0-.03, .60, CREAM, .005, (xi-.005, Y((a0+b0)/2), 1.55)))
        for k in range(3):
            w = (a1-b0)/3
            y = Y(b0+w*(k+.5))
            for z, h in (((1.42, .36), (1.74, .20)) if (k+sg) % 3 else ((1.55, .60),)):
                q.join(P.box(.014, w-.03, h, CREAM, .005, (xi-.005, y, z))).join(P.box(.024, .10, .020, RED, .005, (xi-.022, y, z+h/2-.045)))
        q.join(P.box(.004, .16, .05, C.PAPER, 0, (xi-.0135, Y(b0+.31), 1.45)))
        m.join(q if sg > 0 else q.mirrored())
        m.join(label("LAMPS" if sg > 0 else "MANUALS", .022, C.FOLDER), face((sg*(xi-.0155), Y(b0+.31), 1.45), (-sg, 0, 0)))
        ship.solid((sg*(xi+.25), Y((a0+a1)/2), (CAB+zt)/2), (.5, a1-a0, zt-CAB), kind="furniture")
        # green strap rail below the sill
        m.join(P.tube([(sg*(wall_x(k, 1.9)-.055), Y(k), SILL_Z+.055) for k in (31.85, 32.6, 33.35)], .013, GREEN, 8))
        for k in (31.85, 32.6, 33.35):
            xx = wall_x(k, 1.9)
            m.join(P.rod((sg*(xx-.055), Y(k), SILL_Z+.055), (sg*(xx+.02), Y(k), SILL_Z-.01), .009, STEEL))
    z = 1.885+.022
    # port: books in their rack, a folded blanket, a tin box
    rng = np.random.default_rng(5)
    row = books(10, 5, .165)
    m.join(row.turned("z", 90).at(-2.10, Y(31.80), z))
    for k in range(3):
        m.join(C.pillow(.30, .36, .060, ("cloth", pal("#1F4A38", .95), "cloth")[k], .3, 20, 7, .012, k+30).at(-2.10, Y(32.52), z+.030+k*.050))
    m.join(P.box(.24, .34, .15, pal("#8A8A4E", .6), .010, (-2.08, Y(33.0), z+.075))).join(P.box(.25, .35, .02, pal("#8A8A4E", .6), .006, (-2.08, Y(33.0), z+.142))).join(P.box(.012, .05, .04, STEEL, .003, (-1.954, Y(33.0), z+.125))).join(label("TOOLS", .03, C.INK).moved(face((-1.957, Y(33.0), z+.065), (1, 0, 0))))
    # starboard: chart table with a chart, a lamp, a mug and dividers
    chart = P.box(.34, .52, .003, pal("#CFC7AE", .9), 0, (2.08, Y(32.78), z+.0015))
    m.join(chart)
    for k in range(7):
        m.join(C.plate(.30, .0016, pal("#7F8C86", .9)).at(2.08, Y(32.56+k*.073), z+.0022)).join(C.plate(.0016, .46, pal("#7F8C86", .9)).at(1.95+k*.043, Y(32.78), z+.0022))
    m.join(P.tube([(1.96, Y(32.58), z+.0045), (2.05, Y(32.75), z+.0045), (2.16, Y(32.83), z+.0045), (2.20, Y(33.0), z+.0045)], .0018, RED, 4, .05))
    m.join(P.box(.03, .30, .006, pal("#B08A4A", .5), .001).turned("z", 32).at(2.05, Y(32.92), z+.006))
    m.join(C.mug(RED).turned("z", 70).at(1.98, Y(33.28), z))
    m.join(P.cyl(.045, .015, DARK, 14).at(2.20, Y(32.35), z)).join(P.tube([(2.20, Y(32.35), z), (2.20, Y(32.35), z+.20), (2.10, Y(32.42), z+.30)], .007, DARK, 7, .06))
    m.join(P.lathe([(.05, 0), (.028, .05), (.012, .065)], GREEN, 16).join(P.lathe([(.047, .001), (.0, .02)], "lightwarm", 14).flipped()).turned("x", 14).at(2.10, Y(32.42), z+.255))
    m.join(P.box(.20, .28, .05, C.FOLDER, .004, (2.09, Y(32.02), z+.025))).join(P.box(.18, .26, .035, RUSSET, .004).turned("z", 8).at(2.09, Y(32.02), z+.068))
    # rolled sun blinds under the head beam of the first two side windows
    for sg in (-1, 1):
        a, b = plan(3.225, .115)[0], plan(3.225, .115)[1]
        m.join(P.rod((sg*a[1], Y(a[0]+.07), 3.225), (sg*b[1], Y(b[0]-.07), 3.225), .028, "canvas", 12))
        for t in (.12, .5, .88):
            m.join(P.box(.012, .02, .10, C.WEB, 0, (sg*(a[1]-.026), Y(a[0]+(b[0]-a[0])*t), 3.235)))


def add(ship):
    if detail():                                             # the inside is only exported at full detail
        return
    def use(word, pos, faces):
        ship.term("term_cockpit_"+word, pos, word, tuple(faces), 1.2)
    shell(ship)
    headliner(ship)
    dash(ship)
    console(ship, use)
    overhead(ship, use)
    side_consoles(ship, use)
    sticks(ship)
    seats(ship)
    back(ship)
    w = wall_x(32.5, CAB)
    ship.room("cockpit", "Cockpit", (-w, Y(31.4), CAB), (w, Y(FRONT), CEIL), 2)
