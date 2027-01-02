"""The Commons from outside: keel, raft, sheds, jack-up legs, lift pods, engines, crane spine, wheelhouse."""
import functools
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, fittings as F, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from stray.patchwork import P
from .plan import *
from .parts import far_port, fender, flat, lit, pane, pwall, roof, rungs, thrusters, wall_x, wall_y


lattice = functools.partial(W.lattice, sides=4)               # square bar, as nobody gets near it


def outside(ship, hull, sh, skin):
    sh.far = True                                            # welds only where somebody can walk up to them
    keel(ship, hull, sh, skin)
    raft(ship, sh)
    street_roof(ship, sh)
    for r in SHEDS:
        shed(ship, sh, r)
    engines(ship, sh)
    lifts(ship, sh)
    legs(ship, sh)
    ramp(ship, sh)
    call_post(ship)
    tower(ship, sh)
    crane(ship, sh)
    clutter(ship, sh)
    lumps(ship)
    open_well(ship.outside)


def open_well(m):
    """Cut the deck, the box under it and the top of the keel where the stair goes down from the Street to the hold."""
    x0, x1, y0, y1 = WELL
    faces, m.f = m.f, []
    for ids, mat, smooth, uv in faces:
        v = np.array([m.v[i] for i in ids])
        lo, hi = v.min(0), v.max(0)
        if not (hi[2] < .03 and lo[2] > HOLD_TOP and lo[0] < x1 and hi[0] > x0 and lo[1] < y1 and hi[1] > y0):
            m.f.append((ids, mat, smooth, uv))
            continue
        rest = np.hstack([v, uv]) if uv is not None else v
        for k, at, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
            away, rest = [clip(rest, k, at, s) for s in (sign, -sign)]
            if len(away) > 2:
                m.add(away[:, :3], [tuple(range(len(away)))], mat, None if uv is None else away[:, 3:].tolist(), smooth)
            if len(rest) < 3:
                break


def clip(poly, k, at, sign):
    """The part of a flat face on one side of a line: sign 1 keeps what is below `at` on axis k."""
    out = []
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        p, q = (at-a[k])*sign, (at-b[k])*sign
        if p >= 0:
            out.append(a)
        if p*q < 0:
            out.append(a+(b-a)*p/(p-q))
    return np.array(out)


def keel(ship, hull, sh, skin):
    out = ship.outside
    s = KEEL.lines((3, 6, 16)[detail()])
    q = KEEL.qlines((48, 28, 16)[detail()])
    out.join(skin.skin(s, sorted({*q, .17, .83}), 0))
    for port in (False, True):
        out.join(skin.say("MANY HANDS", 64, -8.8, 3.4, pal(W.RUST, .5), 3.7, port, 5+port, .15, W.CREAM, .5, .10, .5))
    ring = [KEEL.point(0, k) for k in q[:-1]]
    out.add(ring, [tuple(range(len(ring)))], "darkmetal")
    # flat bow with the ramp's opening in it
    y, n = BOW, 14
    zs = sorted({*np.linspace(-13.39, -3.02, n), -13.36, -13.3, -13.2, -13.05, -12.85, -3.1, -3.3, HOLD_Z-.1, HOLD_Z+RAMP_H})
    S = BOW-STERN
    r = sh.base
    rows = (-13.39, -12.3, -9.6, HOLD_Z+RAMP_H, -3.0)
    for a, b in zip(zs, zs[1:]):
        wa, wb = max(.1, KEEL.half_width(S, a)), max(.1, KEEL.half_width(S, b))
        row = sum((a+b)/2 > e for e in rows)-1
        n = max(1, round(2*KEEL.half_width(S, (rows[row]+rows[row+1])/2)/2.6))
        spans = [(-wa, wa, -wb, wb, n)]
        if HOLD_Z-.11 < (a+b)/2 < HOLD_Z+RAMP_H:
            k = RAMP_W/2
            spans = [(-wa, -k, -wb, -k, 2), (k, wa, k, wb, 2)]
        for x0, x1, x2, x3, n in spans:
            for k in range(n):
                rng = np.random.default_rng((row, k, int(x0 > 0)))
                g, h = k/n, (k+1)/n
                v = [(x0+(x1-x0)*h, y, a), (x0+(x1-x0)*g, y, a), (x2+(x3-x2)*g, y, b), (x2+(x3-x2)*h, y, b)]
                c = "paint:"+W.shade((W.SLATE, W.SLATE, "#8C8E90", W.SLATE, W.ORANGE)[rng.integers(5)], rng.normal(0, .04))
                w, t = min(4.9, (x1-x0)/n), rng.uniform(0, 1.0)+a-rows[row]
                out.add(v, [(0, 1, 2, 3)], c, [r.uv(*p) for p in ((w, t), (0, t), (0, t+b-a), (w, t+b-a))])
                if fine():
                    if k:
                        out.join(W.bead([((p-.035, y-.002, q), (p, y+.012, q), (p+.035, y-.002, q)) for p, q in ((v[2][0], b), (v[1][0], a))]))
                    if row and a == min(zs, key=lambda e: abs(e-rows[row])):
                        out.join(W.bead([((p[0], y-.002, a+.035), (p[0], y+.012, a), (p[0], y-.002, a-.035)) for p in v[:2]]))
    if detail() < 2:
        for k in (12, 31, 55, 74, 98, 118):                  # weld hoops between the donors
            pts = [KEEL.point(k, t, .05) for t in np.linspace(.02, .98, 25)]
            out.join(P.tube(pts, .16, YELLOW if k % 2 else STEEL, 6))
        for sg in (-1, 1):                                   # portholes along the hold and gallery
            for k in range(20):
                s_ = 60+k*3.3
                zz = -6.2 if k % 5 else -8.5
                x = KEEL.half_width(s_, zz)
                if abs(s_+STERN-28.8) < 3.2 or abs(s_+STERN-57.6) < 3.2:
                    continue
                g = far_port(.34, lit(k+sg)) if fine() else P.cyl(.4, .06, lit(k+sg), 8)
                out.join(g.turned("y", 90*sg).at(sg*(x-.03), s_+STERN, zz))
    if fine():
        for sg in (-1, 1):                                   # pipe runs and thruster plates
            out.join(W.pipes([(sg*9, -50, -4.6), (sg*10.65, -50, -4.6), (sg*10.75, 20, -4.6), (sg*10.5, 50, -4.6), (sg*9, 50, -4.6)], 3, .13, .35, sg, (0, 0, -1), ends=False))
            for y in (-40, 0, 44):
                x = KEEL.half_width(y-STERN, -8)
                out.join(thrusters(4, 3, 1.5, 1.1).turned("y", 90*sg).at(sg*(x-.02), y, -8.0))
    for sg, n in ((1, "right"), (-1, "left")):
        for y, e in ((-40, "aft"), (44, "fore")):
            ship.engine(f"engine_small_{n}_{e}", (sg*10.4, y, -8.0), (sg, 0, 0), .8, "small")


def raft(ship, sh):
    out = ship.outside
    y0, y1 = STERN+1, BOW
    # deck plate, in sections from different yards; the street and sheds stand on it
    for k in range(8):
        a, b = y0+(y1-y0)*k/8, y0+(y1-y0)*(k+1)/8
        out.join(P.box(2*EDGE-(k % 3)*.8, b-a, .24, "deck" if k % 2 else "plate", 0, (0, (a+b)/2, -.14)))
    out.join(P.box(17, y1-y0-1, 2.9, "darkmetal", 0, (0, (y0+y1)/2-.4, -1.7)))
    for sg in (-1, 1):
        out.join(lattice((sg*(EDGE-.6), y0, -1.4), (sg*(EDGE-.6), y1, -1.4), .9, 2.1, 42, YELLOW, .13))
        out.join(lattice((sg*12.4, y0, -1.5), (sg*12.4, y1, -1.5), .8, 2.0, 34, pal(W.RUST, .7, .2), .12))
        for k in range(16 if detail() < 2 else 0):
            y = y0+2+(y1-y0-4)*k/15
            out.join(lattice((sg*9, y, -1.6), (sg*(EDGE-.9), y, -1.3), .5, 1.7, 5, YELLOW if k % 3 else STEEL, .09))
        # two prongs that carry the wheelhouse and guard the ramp
        out.join(sh.box("yellow" if sg > 0 else "slate", 7.0, 13.6, 2.4, (sg*10.4, y1+6.7, -1.3)))
        out.join(P.box(7.2, .5, 2.7, DARK, 0, (sg*10.4, y1+13.72, -1.3)))
        if detail() < 2:
            for k in range(5):
                t = fender(.75, .35) if fine() else P.cyl(.75, .35, "rubber", 10)
                out.join(t.turned("x", -90).at(sg*(7.7+k*1.35), y1+13.65, -1.3))
            for z in (-.5, -2.1):
                out.join(P.box(7.04, 13.3, .12, STEEL, 0, (sg*10.4, y1+6.7, z)))
        if fine():
            for k in range(3):
                out.join(P.cyl(.3, .32, DARK, 12).turned("x", -90).at(sg*(8+k*2.2), y1+13.3, .45))
                out.join(P.cyl(.26, .02, "light", 12).turned("x", -90).at(sg*(8+k*2.2), y1+13.63, .45)).join(P.box(.12, .16, .32, YELLOW, 0, (sg*(8+k*2.2), y1+13.42, .04)))
            rail(out, [(sg*7.1, y1+.3), (sg*7.1, y1+13), (sg*13.7, y1+13), (sg*13.7, y1+.2)])
            rail(out, [(sg*(EDGE-.25), y0+.5), (sg*(EDGE-.25), y1-.4), (sg*14.2, y1-.4)])
        ship.lamp(f"light_prow_{'right' if sg > 0 else 'left'}", (sg*10.2, y1+13.8, .45), "#FFF4E0", 8, 180, "landing", (0, 1, -.35))
    if fine():
        rail(out, [(-9, y0+.3), (-21.5, y0+.3)])
        rail(out, [(9, y0+.3), (21.5, y0+.3)])


def rail(out, pts, z=0.0, gap=2.4):
    """Deck railing, 1.05 m high like every other rail in the game."""
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        for h, r in ((1.05, .035), (.55, .022)):
            out.join(P.rod((ax, ay, z+h), (bx, by, z+h), r, YELLOW, 5))
        n = max(1, round(math.hypot(bx-ax, by-ay)/gap))
        for k in range(n+1):
            x, y = ax+(bx-ax)*k/n, ay+(by-ay)*k/n
            out.join(P.box(.05, .05, 1.05, YELLOW, 0, (x, y, z+.52)))


def doorway(x, z, w, h):
    """The hole a door needs in a wall_y."""
    return [(x-w/2-.03, x+w/2+.03, z, z+h+.03)] if fine() else ()


def street_roof(ship, sh):
    out = ship.outside
    a, b, c = STREET
    names = ("cream", "yellow", "mixed", "green", "grey", "orange", "bone", "blue", "mixed", "slate", "cream")
    n = len(names)
    for sg in (-1, 1):
        for k in range(n):
            y0, y1 = a+(b-a)*k/n, a+(b-a)*(k+1)/n
            # only where no shed stands: a full wall here would shut the doors and shop windows behind it
            holes = [(max(y0, r.y0-.3), min(y1, r.y1+.3), 0, r.h+.32) for r in SHEDS if r.side == sg and r.y0-.3 < y1 and r.y1+.3 > y0]
            out.join(wall_x(sh, names[(k*3+sg) % n], sg*4.17, sg, y0, y1, 0, c+.35, holes))
    for k in range(n):
        y0, y1 = a+(b-a)*k/n, a+(b-a)*(k+1)/n
        ym, gz = (y0+y1)/2, c+.35
        rz = gz+(1.3, 1.7, 1.1)[k % 3]
        out.join(sh.prism(names[k], [(-4.5, gz-.1), (4.5, gz-.1), (4.5, gz), (0, rz), (-4.5, gz)], y0+.05, y1-.05) if detail() else _lid(sh, names[k], y0+.05, y1-.05, gz, rz))
        if detail() < 2:
            p, q = y0+1.4, y1-1.4                            # the Street's ceiling from above, round its skylights
            for xa, xb, ya, yb in ((-4.17, 4.17, y0, p), (-4.17, 4.17, q, y1), (-4.17, -2.9, p, q), (-.7, .7, p, q), (2.9, 4.17, p, q)):
                out.add([(xa, ya, c+.01), (xb, ya, c+.01), (xb, yb, c+.01), (xa, yb, c+.01)], [(0, 1, 2, 3)], "canvas")
            for y in (y0+.05, y1-.05):
                out.join(P.tube([(-4.5, y, gz), (0, y, rz+.05), (4.5, y, gz)], .09, YELLOW, 6))
    out.join(wall_y(sh, "mixed", b+.1, 1, -4.17, 4.17, 0, c+.35, doorway(-3.15, 0, 1.1, 2.1)))


def _lid(sh, name, y0, y1, gz, rz):
    """One length of street roof with a long pane each side."""
    m = Mesh()
    for sg in (-1, 1):
        p = [(sg*4.5, y0, gz), (sg*4.5, y1, gz), (0, y1, rz), (0, y0, rz)]
        if sg < 0:
            p = [p[1], p[0], p[3], p[2]]
        e = [(sg*4.5, y0, gz), (sg*4.5, y1, gz), (sg*4.17, y1, gz), (sg*4.17, y0, gz)]
        m.add(e, [(0, 1, 2, 3)[::-sg]], "canvas")            # under the eaves
        m.join(W.glazed(*p, lambda *q: sh.quad(name, *q), (.1, .1, .28, .22), bars=3, glass="glassclear", thick=.05))
    for y in (y0, y1):
        v = [(-4.5, y, gz), (4.5, y, gz), (0, y, rz)]
        m.add(v+[(x, y+.01, z) for x, y, z in v], [(0, 1, 2), (5, 4, 3)], "canvas")           # seen from the Street through the skylights, and from the deck
    return m


def shed(ship, sh, r):
    out, sg = ship.outside, r.side
    X, y0, y1, top = r.depth+.3, r.y0-.3, r.y1+.3, r.h+.32
    holes = [(c-w/2, c+w/2, z, z+h) for c, w, z, h in windows(r)]
    out.join(wall_x(sh, r.donor, sg*X, sg, y0, y1, 0, top, holes if fine() else ()))
    lo, hi = (4.17, X) if sg > 0 else (-X, -4.17)
    for y, s in ((y0, -1), (y1, 1)):
        out.join(wall_y(sh, r.donor, y, s, lo, hi, 0, top))
    for k, (c, w, z, h) in enumerate(windows(r)):
        out.join(pane(sg*X, c, z+h/2, sg, w, h, k+int(abs(r.y0)), pal(W.CREAM) if r.roof == "glass" else STEEL, True))
    roof(sh, r, out)
    if detail() < 2:
        for y in (y0, y1):                                   # corner posts and a base rail
            out.join(P.box(.22, .22, top, YELLOW if r.donor != "yellow" else DARK, .02, (sg*X, y, top/2)))
        out.join(P.box(.16, y1-y0, .3, DARK, 0, (sg*(X+.04), (y0+y1)/2, .15)))
    if fine():
        rng = np.random.default_rng(int(abs(r.y0)*7)+1)
        for k, (c, w, z, h) in enumerate(windows(r)):
            if r.roof != "glass" and k % 2:                  # tin shades and washing
                out.join(P.box(.7, w+.4, .05, pal(r.awning, .7), 0, (0, 0, 0)).turned("y", sg*20).at(sg*(X+.32), c, z+h+.28))
        out.join(P.tube([(sg*(X+.14), y0+.6, 0), (sg*(X+.14), y0+.6, top-.2), (sg*(X-.3), y0+.6, top+.2)], .07, COPPER, 7, .2))
        out.join(P.box(.5, 1.0, .8, pal(W.GREYP), .05, (sg*(X+.25), r.y1-(r.y1-r.y0)/len(windows(r)), 1.9)))


def engines(ship, sh):
    out = ship.outside
    hw, y0, y1, h = ENGINE
    # engine house on the deck, then a welded thrust frame behind it
    out.join(sh.box("grey", 2*hw+.7, y1-y0+.5, h+.5, (0, (y0+y1)/2-.05, (h+.5)/2), skip="zY"))
    out.join(wall_y(sh, "grey", y1+.2, 1, -hw-.35, hw+.35, 0, h+.5, doorway(0, 0, 1.6, 2.4)))
    out.join(sh.box("yellow", 2*hw+1.6, 1.0, h+1.4, (0, y0-.9, (h+1.4)/2)))
    out.join(sh.box("soot", 19.4, 3.4, 9.6, (0, STERN-1.6, -7.4)))
    if detail() < 2:
        for sg in (-1, 1):
            for k in range(4):
                out.join(pane(sg*(hw+.36), -59.4+k*3.6, 1.9, sg, 1.2, 1.0, k))
            out.join(lattice((sg*9.6, STERN-1.5, -12), (sg*9.6, y0-1, h+1), .9, .9, 9, YELLOW, .12))
            out.join(P.rod((sg*4.5, STERN-3, -8), (sg*9.4, STERN-1, 0), .25, YELLOW, 8))
        for k in range(3):                                   # chimneys and coolers on the engine house
            x = -5.5+k*4.2
            out.join(sh.drum(("orange", "cream", "soot")[k], [(.75, 0), (.75, 4.2+k*.9), (.95, 4.4+k*.9), (.95, 4.9+k*.9)], 16).at(x, -50.5, h+.4))
            out.join(P.cyl(.948, .05, "throat", 16).at(x, -50.5, h+5.27+k*.9))
        out.join(P.box(4.2, 6.5, 1.4, pal(W.SLATE), .08, (4.8, -56.4, h+1.1)))
        for k in range(8 if fine() else 0):
            out.join(P.box(4.0, .14, 1.0, "bare", 0, (4.8, -59.1+k*.78, h+2.2)))
    hue = ("soot", "orange", "bone", "blue", "yellow")
    outer = ("darkmetal", COPPER, "bare", "darkmetal", pal(W.RUST, .5, .7))
    t = rot("x", -90)
    total = sum(m[2]**2 for m in MAIN)
    for k, (x, z, r, ln) in enumerate(MAIN):
        base = -80+ln
        front = STERN-3.0 if z < 0 else y0-1.0
        th = (.34, .30, .42, .36, .28)[k]
        bell = lambda t: r*(th+(1-th)*t**.62)                    # the nozzle's radius, t of its length from the throat
        out.join(W.nozzle(r, ln, th, outer[k], 40), chain(T(x, -80, z), t))
        d = front-base+.4
        R = r*.72
        if k in (2, 4):
            m = _facet(sh, hue[k], [(R*.7, 0), (R*1.15, d*.3), (R*1.15, d)], 8)
        else:
            m = sh.drum(hue[k], [(R*.6, 0), (R, d*.25), (R, d)], 24, cap0=True)
        out.join(m, chain(T(x, base-.1, z), t))
        if detail() < 2:
            for q in (.35, .7):
                out.join(P.lathe([(R*(1.15 if k in (2, 4) else 1), -.1), (R*1.2, 0), (R*(1.15 if k in (2, 4) else 1), .1)], STEEL, 24), chain(T(x, base-.1+d*q, z), t))
        if fine():
            for a in (30, 150, 270):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                b = bell(.45)+.05                                # on the bell, not through it
                out.join(P.rod((x+R*c, front, z+R*s), (x+b*c, base-ln*.45, z+b*s), .1, STEEL, 6))
            for j in range(3):
                b, a, e = bell(.4/ln), math.radians(35+25*j), z+.3*j
                out.join(W.pipes([(x+R*.8, front+.2, e+R*.7), (x+R*.95, base+.8, e+R*.75), (x+b*math.cos(a), base-.4, z+b*math.sin(a))], 1, .12, seed=k+j, ends=False))
        ship.engine(f"engine_main_{k+1}", (x, -80, z), (0, -1, 0), r, thrust=round(r*r/total, 4))


def _facet(sh, name, prof, n):
    m = Mesh()
    a = [math.pi*(2*k+1)/n for k in range(n)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            b, c = a[k], a[(k+1) % n]
            p = lambda r, t, z: (r*math.cos(t), r*math.sin(t), z)
            m.join(sh.quad(name, p(r0, b, z0), p(r0, c, z0), p(r1, c, z1), p(r1, b, z1)))
    r, z = prof[0]
    return m.add([(r*math.cos(t), r*math.sin(t), z) for t in a], [tuple(range(n))[::-1]], "darkmetal")


def lifts(ship, sh):
    out = ship.outside
    hue = ("orange", "slate", "cream", "yellow", "green", "bone", "blue", "mixed")
    side = lambda y, z: KEEL.half_width(y-STERN, z)
    for i, (x, y, z) in enumerate(LIFT):
        sg = np.sign(x)
        L = -2.9-(z+2.2)
        if i % 3 == 1:
            m = sh.box(hue[i], 5.0, 5.4, L, (0, 0, L/2))
        elif i % 3 == 2:
            m = _facet(sh, hue[i], [(2.0, 0), (2.75, 1.2), (2.75, L)], 8)
        else:
            m = sh.drum(hue[i], [(1.9, 0), (2.5, .8), (2.5, L)], 24, cap0=True)
        out.join(m.at(x, y, z+2.2))
        if i % 3 != 1:                                       # closed on top, under the raft
            out.join(P.cyl(2.5, .04, "darkmetal", 24 if i % 3 == 0 else 8).turned("z", 0 if i % 3 == 0 else 22.5).at(x, y, -2.93))
        out.join(W.nozzle(2.05, 2.4, .42, "darkmetal" if i % 2 else COPPER, 32).at(x, y, z))
        if detail() < 2:
            for a in range(4):                               # gimbal struts
                c, s = math.cos(a*math.pi/2+.78), math.sin(a*math.pi/2+.78)
                out.join(P.rod((x+2.1*c, y+2.1*s, z+2.6), (x+1.80*c, y+1.80*s, z+.9), .1, STEEL, 6))
            for e in (-1, 1):
                out.join(P.rod((sg*(side(y+e*2, -8.5)-.15), y+e*2, -8.5), (x-sg*2.2, y+e*1.4, -4.2), .22, YELLOW, 8))
        if fine():
            out.join(W.pipes([(sg*(side(y+.4, -5)-.05), y+.4, -5), (x-sg*2, y+.4, -5.2)], 3, .1, .3, i, (0, 0, -1)))
            if i % 3 != 1:
                out.join(P.lathe([(2.5, -.08), (2.62, 0), (2.5, .08)], STEEL, 24).at(x, y, z+4.5))
        ship.engine(f"engine_lift_{i+1}", (x, y, z), (0, 0, -1), 2.05, "lift")


def legs(ship, sh):
    """Jack-up legs like a harbour barge: they climb through collars in the raft."""
    out = ship.outside
    for i, (x, y, g) in enumerate(FEET):
        n = ("rear", "mid", "front")[i//2]+("_right" if x > 0 else "_left")
        out.join(sh.box(("yellow", "orange", "grey")[i % 3], 3.0, 3.0, 2.6, (x, y, .4)))
        out.join(P.box(3.3, 3.3, .3, DARK, 0, (x, y, 1.75)))
        out.join(P.box(2.0, 2.0, .02, "throat", 0, (x, y, 1.91)))
        out.join(P.box(3.3, 3.3, .3, DARK, 0, (x, y, -2.6)))
        if fine():
            for a in (-1, 1):
                for b in (-1, 1):
                    out.join(P.cyl(.28, 1.2, "bare", 10).at(x+a*1.35, y+b*1.35, 1.9))
                    out.join(P.cyl(.4, .35, RED, 10).at(x+a*1.35, y+b*1.35, 3.0))
        leg = ship.part("gear_"+n, (x, y, 0))
        leg.join(W.lattice((0, 0, g+1.2), (0, 0, 3.4), 1.7, 1.7, 14, YELLOW if i % 2 else STEEL, .17, up=(0, 1, 0)))
        leg.join(P.cyl(.55, 22.4, "bare", 12).at(z=g+1.0))
        leg.join(P.lathe([(2.62, 0), (2.7, .06), (2.7, .22), (2.62, .28), (1.25, .28), (1.15, .34), (1.15, 1.05), (1.25, 1.10), (1.25, 1.22), (0, 1.22)], "darkmetal", 40, cap0=True).at(z=g))
        if detail() < 2:
            for k in range(8):                               # gussets from the pad up to the socket
                leg.join(P.slab([(1.10, .27), (2.45, .27), (2.45, .36), (1.10, 1.02)], -.06, .06, YELLOW if k % 2 else STEEL).turned("x", 90).turned("z", 45*k).at(z=g))
        if fine():
            leg.join(W.bolts([(2.56*math.cos(t), 2.56*math.sin(t), g+.27) for t in np.linspace(0, 6.283, 25)[:-1]], .055, .05))
            leg.join(P.lathe([(1.15, .60), (1.20, .62), (1.20, .70), (1.15, .72)], pal(W.ORANGE), 32).at(z=g))
        leg.join(P.box(2.0, 2.0, .25, YELLOW, 0, (0, 0, 3.45)))
        if fine():
            leg.join(P.nav_light("lightred", .14).at(0, 0, 3.6))
        ship.moves(leg, "gear", slide=-7.5, axis="z", rest=1)
        ship.foot("gear_"+n, (x, y, g))


def call_post(ship):
    """The ramp's switch on a truss that hangs from the starboard prong to the ground, and swings up behind it in flight."""
    x, y, z = 10.2, 79.0, -3.0
    L = z-GROUND
    for s in (-1, 1):
        ship.outside.join(P.box(.06, .5, .55, STEEL, .01, (x+s*.24, y, z+.17)))
    ship.outside.join(P.rod((x-.30, y, z), (x+.30, y, z), .06, DARK, 14))
    p = ship.part("call_post", (x, y, z))
    p.join(P.box(.40, .34, .42, YELLOW, .02, (0, 0, -.18)))
    p.join(W.lattice((0, 0, -.35), (0, 0, -L+.10), .30, .30, 26, YELLOW, .025, up=(0, 1, 0)))
    p.join(P.box(.9, .9, .06, "darkmetal", .01, (0, 0, -L+.03))).join(P.box(.44, .44, .06, STEEL, .01, (0, 0, -L+.09)))
    if fine():
        p.join(W.bolts([(a*.36, b*.36, -L+.06) for a in (-1, 1) for b in (-1, 1)], .03, .03))
        p.join(P.tube([(.10, .10, -.4), (.10, .10, -L+1.7)], .02, BLACK, 6))

    class Post:                                              # the button's box rides on the truss
        outside = type("On", (), {"join": staticmethod(lambda m: p.join(m.at(-x, -y, -z)))})
        button, lamp = ship.button, ship.lamp
    F.door_button(Post, "door_ramp", (x, y+.42, GROUND+1.45), (0, 1, 0), YELLOW, .22)
    ship.moves(p, "gear", turn=90, axis="x", rest=1)
    ship.solid((x, y, GROUND+1.2), (.6, .6, 2.4), kind="furniture")


def ramp(ship, sh):
    """Bow ramp in two leaves. Modelled shut: standing up, the outer leaf folded down its front."""
    out, sh.far = ship.outside, False
    w, L, t = RAMP_W-.1, RAMP_LEN, .34
    hy, hz = BOW+.22, HOLD_Z-.02

    def leaf(name):                                          # standing up, walking side at y = 0 facing aft
        m = P.box(w, .1, L-.06, "grate", 0, (0, .05, L/2))
        m.join(sh.box(name, w, t-.1, L-.06, (0, .1+(t-.1)/2, L/2), skip="y"))
        if detail() < 2:
            for k in range(int(L/.9) if fine() else 0):
                m.join(P.box(w-.5, .035, .06, YELLOW, 0, (0, -.012, .5+k*.9)))
            for sg in (-1, 1):
                m.join(P.box(.14, .3, L-.1, YELLOW, .02, (sg*(w/2-.07), .02, L/2)))
        return m
    a = ship.part("door_ramp", (0, hy, hz))
    a.join(leaf("yellow"))
    if fine():
        a.join(sh.plate("ramp", 6.2, 1.24).turned("z", 180).at(0, t+.005, 10.4))
    ship.moves(a, "door_ramp", turn=-(90+RAMP_ANGLE), axis="x", start=.3)
    b = ship.part("door_ramp_tip", (0, hy+t+.04, hz+L), "door_ramp")
    b.join(leaf("orange").at(0, -t-.04, 0).turned("x", 180))
    b.join(P.box(w, .1, .5, DARK, 0, (0, 0, 0)).at(0, -t+.1, L-.2).turned("x", 180))
    ship.moves(b, "door_ramp", turn=180, axis="x", end=.55)
    if detail() < 2:
        for sg in (-1, 1):
            out.join(P.box(.5, .5, RAMP_H+.5, YELLOW, .04, (sg*(RAMP_W/2+.27), BOW+.2, HOLD_Z+RAMP_H/2)))
            out.join(P.cyl(.3, .6, DARK, 12).turned("y", 90).at(sg*(w/2+.31)-.3, hy, hz))   # beside the leaf: inside its width it would cut the grate
            out.join(P.rod((sg*4.1, BOW+.1, HOLD_Z+RAMP_H-.2), (sg*4.1, BOW+.1, -.5), .12, STEEL, 6))
        out.join(P.box(RAMP_W+1.6, .4, .5, YELLOW, .04, (0, BOW+.05, HOLD_Z+RAMP_H+.25)))
    out.join(P.box(RAMP_W, .22, .2, "darkmetal", 0, (0, BOW-.07, HOLD_Z-.105)))       # sill
    ship.door("door_ramp", (0, BOW-.05, HOLD_Z), (RAMP_W, RAMP_H), ("hold", "outside"), airtight=True, seconds=14)
    ship.solid((0, BOW+.1, HOLD_Z+RAMP_H/2), (RAMP_W, .2, RAMP_H), door="door_ramp")
    an = math.radians(RAMP_ANGLE)
    d = np.array([0, math.cos(an), -math.sin(an)])
    up = np.array([0, math.sin(an), math.cos(an)])
    c = np.array([0, hy, hz])+d*(L+.1)-up*.17
    ship.solid(tuple(c), (w, 2*L+.2, .34), rot("x", -RAMP_ANGLE), "ramp", "door_ramp", "open")
    ship.solid((0, BOW+.05, HOLD_Z-.07), (RAMP_W, .8, .12), kind="floor")
    ship.entry("entry", (0, hy+2*L*math.cos(an)+1.6, GROUND), "door_ramp")
    sh.far = True


def tower(ship, sh):
    out = ship.outside
    y0, y1, h = TOWER
    out.join(sh.box("cream", 8.7, y1-y0+.17, h+.4, (0, (y0+y1)/2-.015, (h+.4)/2), skip="zyY"))
    out.join(wall_y(sh, "cream", y0-.1, -1, -4.35, 4.35, 0, h+.4, doorway(-3.15, 0, 1.1, 2.1)))
    out.join(wall_y(sh, "cream", y1+.07, 1, -4.35, 4.35, 0, h+.4, doorway(3.1, BRIDGE_Z, 1.0, 2.05)))
    if detail() < 2:
        for sg in (-1, 1):
            for z in (1.7, 4.7, 7.7, 10.6):
                out.join(pane(sg*4.36, (y0+y1)/2, z, sg, 1.2, 1.0, int(z), STEEL))
            for y in (y0-.05, y1):
                out.join(P.box(.3, .3, h+.4, YELLOW, .03, (sg*4.35, y, (h+.4)/2)))
    # the wheelhouse stands out over the bow on two lattice legs
    hw, a, b, c = BRIDGE
    z0, z1 = BRIDGE_Z-.35, c+.3
    X, F, Bk = hw+.35, b+.35, a-.05
    skin = lambda name: (lambda *q: sh.quad(name, *q))
    vz = lambda z: (z-z0)/(z1-z0)
    lo, hi = vz(9.95), 1-vz(11.45)
    G = "glass"
    out.join(W.glazed((X, F, z0), (-X, F, z0), (-X, F, z1), (X, F, z1), skin("orange"), (.055, .055, lo, hi), bars=6, thick=.12, glass=G))
    for sg in (-1, 1):
        q = [(X, Bk, z0), (X, F, z0), (X, F, z1), (X, Bk, z1)]
        if sg < 0:
            q = [(-x, y, z) for x, y, z in (q[1], q[0], q[3], q[2])]
        out.join(W.glazed(*q, skin("green" if sg < 0 else "cream"), (.17, .06, lo, hi) if sg > 0 else (.06, .17, lo, hi), bars=4, thick=.12, glass=G))
    out.join(wall_y(sh, "slate", Bk, -1, -X, X, z0, z1, doorway(3.1, BRIDGE_Z, 1.0, 2.05)))
    out.join(sh.box("slate", 2*X+.9, F-Bk+.9, .3, (0, (F+Bk)/2+.2, z1+.15)))
    out.join(P.box(2*X, F-Bk, .2, "darkmetal", 0, (0, (F+Bk)/2, z0-.1)))
    for sg in (-1, 1):
        out.join(lattice((sg*8.0, BOW+4.5, -.1), (sg*4.9, b-1.5, z0-.2), 1.1, 1.1, 8, YELLOW, .11, .8, (0, 1, 0)))
        if detail() < 2:
            out.join(P.rod((sg*4.2, y1, 2.5), (sg*4.9, b-1.6, z0-.3), .16, STEEL, 6))
            out.join(P.rod((sg*4.9, y1, z0-.4), (sg*4.9, b, z0-.4), .2, YELLOW, 6))
    if detail() < 2:
        out.join(sh.plate("name", 8.4, 1.0).turned("z", 180).at(0, F+.55, z1+.75))
        out.join(P.box(8.6, .1, 1.12, YELLOW, 0, (0, F+.48, z1+.75)))
        for k in range(6):
            x = -4.4+k*1.76
            out.join(P.cyl(.26, .3, DARK, 12).turned("x", -90).at(x, F+.35, z1+1.6))
            out.join(P.cyl(.22, .02, "light", 12).turned("x", -90).at(x, F+.66, z1+1.6))
        out.join(P.box(9.4, .12, .12, YELLOW, 0, (0, F+.4, z1+1.35)))
        # masts, dish, horn
        out.join(P.tube([(-3.2, a+2, z1), (-3.2, a+2, 19.6)], .09, STEEL, 6))
        out.join(P.tube([(-4.4, a+2, 17.2), (-2, a+2, 17.2)], .05, STEEL, 6))
        out.join(P.nav_light("lightred", .2).at(-3.2, a+2, 19.6))
        dish = P.lathe([(.25, 0), (1.0, .22), (1.5, .6)], pal(W.CREAM), 20)
        dish.join(P.lathe([(.25, .04), (1.0, .26), (1.5, .6)], pal(W.GREYP), 20).flipped())
        out.join(dish.turned("x", -50).at(2.6, a+2.6, z1+1.9))
        out.join(P.cyl(.18, 1.9, YELLOW, 10).at(2.6, a+2.6, z1))
        out.join(P.box(2.0, 1.4, .9, pal(W.TEAL), .05, (-.4, a+2, z1+.7)))
    if fine():
        rail(out, [(-X-.2, Bk+.5), (-X-.2, F-.6), (X+.2, F-.6), (X+.2, Bk+.5)], z1+.3, 1.6)
    ship.lamp("light_nav_left", (-X-.2, b, z0), "#FF3A26", 2, 20, "nav")
    ship.lamp("light_nav_right", (X+.2, b, z0), "#54F08A", 2, 20, "nav")
    out.join(P.nav_light("lightred", .22).turned("y", -90).at(-X, b-.5, z0+.4))
    out.join(P.nav_light("lightgreen", .22).turned("y", 90).at(X, b-.5, z0+.4))


def crane(ship, sh):
    """The spine: two lattice rails over the street and a crane that walks along them."""
    out = ship.outside
    a, b, z = -44.0, 54.0, 10.6
    for sg in (-1, 1):
        out.join(lattice((sg*4.6, a, z), (sg*4.6, b, z), .8, 1.2, 44, YELLOW, .1))
        if detail() < 2:
            for k, y in enumerate((-43, -33.1, -22.5, -7, 1.6, 8.6, 21.0, 22, 37.6, 53.6)):
                if y in (21.0,):
                    continue
                out.join(P.tube([(sg*4.55, y, 5.4), (sg*4.6, y, z-.6)], .17, YELLOW if k % 3 else STEEL, 8))
                if k % 2 == 0:
                    out.join(P.rod((sg*4.6, y, 6.6), (sg*4.6, y+(2.6 if y < 50 else -2.6), z-.6), .09, YELLOW, 6))
    for k in range(9 if detail() < 2 else 0):
        y = a+1+(b-a-2)*k/8
        out.join(P.tube([(-4.6, y, z+.6), (4.6, y, z+.6)], .14, YELLOW, 6))
    c = ship.part("crane", (0, -18, z+.8))
    c.join(sh.box("yellow", 11.0, 3.6, .7, (0, 0, .35)))
    c.join(sh.box("orange", 3.0, 3.0, 2.4, (0, -.3, 1.9)))
    c.join(lattice((0, .8, 1.6), (0, 23, 6.2), 1.5, 1.4, 15, YELLOW, .12, .55))
    c.join(lattice((0, -1, 2.2), (0, -7.5, 2.4), 1.4, 1.0, 4, YELLOW, .11))
    c.join(sh.box("soot", 2.6, 2.0, 1.8, (0, -7.6, 1.9)))
    c.join(P.cyl(.45, .7, STEEL, 14).turned("y", 90).at(-.35, 23.1, 6.2))
    if detail() < 2:
        c.join(P.tube([(0, -.6, 3.1), (0, -1.2, 6.8)], .14, YELLOW, 6))
        for p in ((0, 15, 5.2), (0, -7.2, 2.9)):
            c.join(P.rod((0, -1.2, 6.8), p, .05, STEEL, 5))
        c.join(pane(1.5, .3, 2.1, 1, 1.2, 1.0, 1)).join(pane(-1.5, .3, 2.1, -1, 1.2, 1.0, 1))
        c.join(P.rod((0, 23.2, 5.8), (0, 23.2, 2.4), .03, STEEL, 5))
        c.join(W.claw(1.1).at(0, 23.2, 2.4))
    ship.moves(c, "crane", slide=26, axis="y")
    ship.mark("crane_hook", (0, 5.2, z+1.8))
    ship.mark("cam_belly", (0, 20.0, -14.05))                 # the flight screen looks straight down from here


def clutter(ship, sh):
    """Everything that never found a place indoors."""
    out = ship.outside
    # tank farm to starboard aft, silos to port aft
    for k, (x, y) in enumerate(((7.4, -36.2), (12.6, -36.2), (7.4, -41.8), (12.6, -41.8))):
        h = (6.4, 5.2, 4.6, 7.0)[k]
        out.join(sh.drum(("cream", "orange", "grey", "green")[k], [(2.2, 0), (2.2, h), (1.5, h+.8), (0, h+1.0)], 24).at(x, y, 0))
        if detail() < 2:
            for z in (.6, h*.5, h-.3):
                out.join(P.lathe([(2.2, -.06), (2.28, 0), (2.2, .06)], STEEL, 24).at(x, y, z))
        if fine():
            out.join(rungs(h+.9).at(x, y-2.35, 0))
            out.join(W.pipes([(x, y+1.6, h+.6), (x, y+2.7, h+.4), (x, y+2.7, .005)], 2, .1, .3, k, (1, 0, 0)))
    for k, (x, y, r, h) in enumerate(((-7.6, -35.0, 2.6, 8.2), (-13.0, -35.6, 2.2, 7.0), (-9.4, -41.4, 2.5, 6.2))):
        out.join(sh.drum(("bone", "yellow", "mixed")[k], [(r*.3, 1.0), (r, 2.4), (r, h), (0, h+1.6)], 20).at(x, y, 0))
        for a in range(4):
            c, s = r*.8*math.cos(a*1.57+.78), r*.8*math.sin(a*1.57+.78)
            out.join(P.rod((x+c, y+s, 0), (x+c, y+s, 2.6), .12, YELLOW, 6))
    # foundry chimneys, up past the crane rails
    for k, (x, y, h) in enumerate(((-9.2, 42.5, 15.4), (-11.4, 51.6, 13.2))):
        out.join(sh.drum(("orange", "soot")[k], [(.8, 0), (.62, h-6.6), (.82, h-6.5), (.82, h-5.9)], 16).at(x, y, 6.2))
        out.join(P.cyl(.818, .05, "throat", 16).at(x, y, h+.28))
        if fine():
            for a in (0, 2.1, 4.2):
                out.join(P.rod((x, y, h-1.6), (x+3.0*math.cos(a), y+3.0*math.sin(a), 7.4), .03, STEEL, 4))
    # along the edges: containers, a small boat, drums, tarps
    rng = np.random.default_rng(12)
    names = ["orange", "cream", "blue", "green", "yellow", "mixed", "bone", "grey"]
    for sg in (-1, 1):
        y = -60.5
        while y < 61:
            L = rng.uniform(5.4, 6.4)
            if any(abs(y+L/2-f) < L/2+2.2 for f in (-48, 0, 48)):
                y += 1.0
                continue
            if rng.random() < .62:
                n = 1+int(rng.random() < .45)
                x = 18.9+rng.uniform(-.3, .5)
                for j in range(n):
                    out.join(sh.box(names[rng.integers(8)], 2.45, L, 2.55, (sg*(x-j*.15), y+L/2+j*.2, 1.28+j*2.58), skip="" if j else "z"))
                    if detail() < 2 and rng.random() < .6:
                        for q in (-1.4, 1.4):
                            out.join(pane(sg*(x-j*.15+1.23), y+L/2+q+j*.2, 1.5+j*2.58, sg, 1.2, 1.0, int(y*2+q+j)+60))
                if fine() and n == 1 and rng.random() < .7:   # roof garden, washing or a tarp
                    for q in range(3):
                        out.join(W.plant(2.2, q+int(y) % 5).at(sg*x, y+1.2+q*1.7, 2.56))
            elif fine():
                for q in range(int(rng.integers(3, 8))):
                    out.join(W.drum((W.ORANGE, W.BLUE, W.GREYP, W.RUST)[rng.integers(4)]).at(sg*(18.4+rng.uniform(0, 2)), y+rng.uniform(.4, L-.4), 0))
                out.join(W.crate((W.GREEN, W.ORANGE, W.CREAM)[rng.integers(3)]).at(sg*17.2, y+1.5, 0))
            y += L+rng.uniform(.5, 1.8)
    if fine():                                               # string lights and washing between the sheds
        for sg in (-1, 1):
            for y in (8.5, -6.9, -22.6, 20.6, 37.6):
                p = [(sg*(5+k*1.6), y, 5.6-1.1*math.sin(math.pi*k/9)) for k in range(10)]
                out.join(P.tube(p, .02, BLACK, 4)).join(P.rod((sg*19.38, y, 0), (sg*19.38, y, 5.7), .05, YELLOW, 6))
                for q in p[1:-1]:
                    out.join(P.cyl(.07, .14, "lightwarm", 6).at(q[0], q[1], q[2]-.16))
        for k in range(9):
            c = (W.CREAM, W.ORANGE, W.BLUE, W.GREEN)[k % 4]
            out.join(P.box(.02, .8, 1.0, pal(c, .95), 0, (-15.6, -13+k*1.15, 3.0)))
        out.join(P.rod((-15.6, -14, 3.5), (-15.6, -3, 3.5), .025, BLACK, 4))
        for y in (-14, -3):
            out.join(P.rod((-15.6, y, 0), (-15.6, y, 3.7), .06, YELLOW, 6))


def lumps(ship):
    ship.shape("keel", [KEEL.point(s, q) for s in (0, 8, 60, 112, 130) for q in (0, .1, .2, .3, .5, .7, .8, .9)])
    b = lambda n, x0, x1, y0, y1, z0, z1: ship.shape(n, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    b("raft", -EDGE, EDGE, STERN, BOW, -2.7, 0)
    b("prong_right", 6.9, 13.9, BOW, 80, -2.7, 0)
    b("prong_left", -13.9, -6.9, BOW, 80, -2.7, 0)
    b("sheds", -14, 14, -46, 56, 0, 7.5)
    b("edge_right", 17, 21.5, -60, 62, 0, 4)
    b("edge_left", -21.5, -17, -60, 62, 0, 4)
    b("tower", -4.4, 4.4, 56.8, 63, 0, 12.4)
    b("bridge", -5.4, 5.4, 63, 72.4, 8.6, 12.3)
    b("engine_house", -9, 9, -63.5, -46, 0, 7.4)
    b("engines", -10, 10, -80, STERN, -12, 7.5)
    for i, (x, y, z) in enumerate(LIFT):
        b(f"pod_{i+1}", x-2.6, x+2.6, y-2.6, y+2.6, z, -2.7)
