"""Dray & Sons Wren, 14 m runabout: the Tern's little sister. Two seats, two bunks, a kettle and room for two crates.

Sizes, lift engines and wheels match data/ships/wren.ron.
"""
import functools
import math
import numpy as np
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from . import dray as D

LENGTH, ORIGIN, GROUND = 14.0, 6.3, -2.304
FLOOR, CEIL = -.98, 1.12
SKIN0 = .55                                                 # the hull starts here; the bells reach back to 0

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(SKIN0, 1.30, -1.02, 1.12, -.1, 2.6, 5), (2.0, 1.46, -1.28, 1.34, -.15, 2.6, 6), (4.0, 1.50, -1.30, 1.38, -.15, 2.7, 6.5),
             (8.3, 1.50, -1.30, 1.38, -.15, 2.7, 6.5), (8.65, 1.49, -1.30, .46, -.16, 2.7, 6.5), (9.5, 1.44, -1.29, .36, -.2, 2.6, 6),
             (10.5, 1.28, -1.24, .22, -.3, 2.4, 5), (11.6, 1.06, -1.13, .08, -.4, 2.2, 3.6), (13.0, .80, -.98, -.02, -.48, 2.1, 2.6), (14.0, .60, -.86, -.12, -.49, 2, 2.2)],
            ORIGIN, round_nose=1.25)
y = lambda s: s-ORIGIN
DOOR = (7.2, 8.15, HULL.q_at(7.7, FLOOR), HULL.q_at(7.7, 1.02))
WINDOWS = [D.window_hole(HULL, s, .42, .46, .46, port) for port in (False, True) for s in (4.55, 5.35, 6.15)+((7.65,) if port else ())]
STEP = .30                                                  # the cockpit floor is one step up, so the pilot sees over the nose
_q = min(q for q in np.linspace(.26, .5, 121) if HULL.point(9.2, q)[0] < 1.16)
CABHOLE = (8.65, 10.45, _q, 1-_q)
SILL = [(1.16, y(8.3)), (1.20, y(9.6)), (.88, y(10.55)), (.32, y(10.85))]
ROOF = [(1.04, y(8.3)), (1.04, y(9.35)), (.76, y(9.98)), (.28, y(10.18))]
SKIRT = [(1.38, y(8.3)), (1.36, y(9.6)), (1.0, y(10.75)), (.36, y(11.1))]
Z_SILL, Z_ROOF, Z_SKIRT = .30, 1.50, -.06
STEP_AT = 8.78
LIFT = [(x, y_, -1.17) for y_ in (2.52, -2.52) for x in (1.08, -1.08)]

# wing sections: leading edge, trailing edge, thickness, up. A strake from behind the door, then a stub.
_w = lambda x, le, te, t, z: ((x, y(le), z), (x, y(te), z-.02), t, (0, 0, 1))
WING = [_w(1.25, 7.15, .95, .30, -1.02), _w(1.62, 5.9, .95, .30, -1.02), _w(2.35, 4.35, .95, .27, -1.0), _w(3.75, 2.95, .85, .20, -.95), _w(4.55, 2.3, .85, .15, -.92),
        _w(4.93, 1.75, .95, .10, -.90), _w(5.0, 1.45, 1.1, .06, -.90)]
FIN = [((1.08, y(2.9), .92), (1.08, y(.62), .92), .22, (1, 0, .2)), ((1.20, y(2.05), 1.5), (1.20, y(.42), 1.5), .19, (1, 0, .2)),
       ((1.32, y(1.38), 2.15), (1.32, y(.28), 2.15), .15, (1, 0, .2)), ((1.38, y(1.08), 2.45), (1.38, y(.27), 2.45), .11, (1, 0, .2)),
       ((1.41, y(.8), 2.60), (1.41, y(.36), 2.60), .05, (1, 0, .2))]


@functools.cache
def paint():
    at = Atlas(4096, 3072, D.IVORY, seed=14)
    at.px_per_m = 200
    hull = at.region(2700, 1700, a=(0, 14), b=(0, 1))
    D.paint_hull(hull, HULL, 1.15, -.98, 13.1, seed=5, rows=14)
    zr = functools.partial(D.zrect, hull, HULL)
    zr(4.9, 6.9, 1.10, 1.24, D.OLIVE, port=False, alpha=.9)
    zr(2.4, 3.3, 1.02, 1.2, "#57544E", port=True, alpha=.9)
    zr(2.9, 4.0, -.78, -.22, "#77736B", port=False, alpha=.9)
    zr(5.3, 6.5, -.80, -.30, "#8A867C", port=True, alpha=.9)
    D.band(hull, HULL, [(SKIN0, -.02), (8.2, -.02), (9.0, -.10), (10.2, -.36), (11.35, -.44)], .15, n=200)
    hull.rect(11.35, 0, 11.95, 1, D.FOREST, rough=.5)        # collar
    hull.seam([(11.95, 0), (11.95, 1)], 4)
    hull.seam([(11.35, 0), (11.35, 1)], 2)
    for s0, s1, z0, z1 in ((1.0, 1.9, .25, .8), (2.5, 3.6, .2, .75), (4.4, 5.2, -.85, -.35)):  # hatches
        for port in (False, True):
            q = [HULL.q_at((s0+s1)/2, z, port) for z in (z0, z1)]
            hull.seam([(s0, q[0]), (s1, q[0]), (s1, q[1]), (s0, q[1]), (s0, q[0])], 3)
            hull.rect(s0+.06, min(q)+.006, s0+.16, min(q)+.016, "#9A2F22")
    for port in (False, True):
        D.label(hull, HULL, "DRAY & SONS", 5.35, -.02, 40, D.IVORY, port)
        D.label(hull, HULL, "WREN", 9.45, -.72, 64, "#2B2A28", port)
        D.label(hull, HULL, "42", 6.55, -.52, 78, "#2B2A28", port)
        D.label(hull, HULL, "42", 11.65, -.44, 42, D.IVORY, port)
        for s, z, t in ((1.45, .15, "OXYGEN"), (3.05, .1+.02, "POWER"), (4.8, -.92, "FUEL"), (10.35, -.95, "BATTERY")):
            D.label(hull, HULL, t, s, z, 11, "#5A2A20", port, font="Barlow-SemiBold.ttf")
    q0, q1 = DOOR[2:]
    m = .03
    hull.seam([(7.2-m, q0), (8.15+m, q0), (8.15+m, q1), (7.2-m, q1), (7.2-m, q0)], 5)
    hull.line([(7.14, q0), (8.21, q0), (8.21, q1), (7.14, q1), (7.14, q0)], 4, "#B8923A", alpha=.8)
    q = [HULL.q_at(7.7, z) for z in (-1.25, -1.05)]
    hull.rect(7.26, q[0], 8.09, q[1], "#191817")              # slot the stair slides out of
    D.weather(hull, HULL, 200)

    wings = []
    for sx in (1, -1):
        wing = at.region(1300, 1000, a=(1.0, 5.1) if sx > 0 else (-5.1, -1.0), b=(y(.7), y(7.3)))
        wing.panels(sorted(sx*x for x in (1.0, 1.7, 2.4, 3.1, 3.8, 4.4, 5.1)), [y(s) for s in (.7, 1.75, 2.8, 3.9, 5, 6.1, 7.3)], rivet=True)
        wing.rect(*sorted((sx*4.45, sx*5.1))[:1], y(.7), *sorted((sx*4.45, sx*5.1))[1:], y(3), D.FOREST, rough=.5)
        wing.text("42", sx*3.95, y(2.3), 70, "#2B2A28")
        wing.rect(min(sx*1.75, sx*2.2), y(2.0), max(sx*1.75, sx*2.2), y(4.6), "#77736B", alpha=.7)
        wing.line([(sx*1.72, y(1.9)), (sx*1.72, y(6))], 5, "#B8923A")
        wing.text("WALK HERE", sx*2.05, y(1.88), 15, "#5A2A20", font="Barlow-SemiBold.ttf")
        wing.streaks(wing.a[0]+.1, y(1), wing.a[1]-.1, y(6), 70, .4, along="b")
        wing.chips(wing.a[0]+.1, y(.8), wing.a[1]-.1, y(6), 80)
        wings.append(wing)
    fin = at.region(620, 420, a=(y(.1), y(3.1)), b=(.85, 2.65))
    fin.panels([y(s) for s in (.1, .7, 1.3, 1.9, 2.5, 3.1)], [.85, 1.3, 1.75, 2.2, 2.65], rivet=True)
    fin.rect(y(.1), 1.98, y(3.1), 2.26, D.FOREST, rough=.5)
    fin_port = at.region(620, 420, a=(y(3.1), y(.1)), b=(.85, 2.65))
    fin_port.panels([y(s) for s in (3.1, 2.5, 1.9, 1.3, .7, .1)], [.85, 1.3, 1.75, 2.2, 2.65], rivet=True)
    fin_port.rect(y(3.1), 1.98, y(.1), 2.26, D.FOREST, rough=.5)
    for f in (fin, fin_port):
        f.text("42", y(1.25), 1.68, 62, "#2B2A28")
        f.streaks(min(f.a), .9, max(f.a), 2.6, 25, .3)
        f.chips(min(f.a), .9, max(f.a), 2.6, 25)
    pod = at.region(900, 500, a=(0, 4), b=(0, 1))
    pod.panels([0, .7, 1.4, 2.1, 2.8, 3.4, 4], [0, .125, .25, .375, .5, .625, .75, .875, 1], rivet=True)
    pod.rect(2.55, 0, 2.7, 1, D.FOREST)
    pod.streaks(0, 0, 4, 1, 40, .5)
    return at, hull, wings, fin, fin_port, pod


def outside(ship):
    at, reg, wreg, freg, fpreg, preg = paint()
    out = ship.outside
    holes = [DOOR, CABHOLE]+WINDOWS
    sl = HULL.lines((.28, .7, 1.6)[detail()], [e for h in holes for e in h[:2]]+[8.3, 8.4, 8.5, 8.65, 13.1])
    ql = HULL.qlines((56, 24, 14)[detail()], [e for h in holes for e in h[2:]])
    out.join(HULL.skin(sl, ql, "paint", reg.uv, holes))
    out.join(HULL.jamb(*DOOR, .14, GREEN))
    D.windows(ship, HULL, WINDOWS)
    D.cab(ship, SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT, bar=.032, over=.13, thick=.07, back_z=CEIL)

    # tail: dark plate, framed surround, two bells, a short belly flap below them
    ring = [HULL.point(SKIN0, q) for q in np.linspace(0, 1, (33, 17, 9)[detail()])[:-1]]
    out.join(P.slab([(p[0]*.99, p[2]*.99) for p in ring], 0, .02, "darkmetal").moved(chain(T(0, y(SKIN0)+.06, 0), rot("x", 90))))
    if detail() < 2:
        out.join(P.tube([(p[0]*.99, p[1]-.02, p[2]*.99) for p in ring+ring[:1]], .07, "darkmetal", 8))
    D.bells(ship, [(-.56, .02), (.56, .02)], y(0), .47, .62)
    flap = ship.part("flap_body", (0, y(SKIN0), -1.02))
    flap.join(P.box(1.9, .62, .07, "tile", .02, (0, -.31, 0)))
    ship.moves(flap, "flap_body", turn=28, axis="x")

    # tank pods along the flanks, with the stacked tail lights
    pr = [(.30, .0), (.38, .08), (.38, 2.5), (.33, 3.0), (.21, 3.4), (.09, 3.6), (0, 3.65)]
    for side in (1, -1):
        m = chain(T(side*1.50, y(.55), -.42), rot("x", -90))
        out.join(P.lathe(pr, "paint", 24, cap0=True, uv=lambda i, t: preg.uv(pr[i][1], t)), m)
        for k, c in enumerate(("lightred", "light", "lightred")):
            out.join(P.lathe([(.075, 0), (.05, .03), (0, .035)], c, 14).moved(chain(T(side*1.50, y(.55)-.002, -.24-.18*k), rot("x", 90))))
        if fine():
            for s in (1.0, 2.2):
                out.join(P.lathe([(.385, 0), (.40, .02), (.40, .06), (.385, .08)], STEEL, 24), chain(m, T(z=s)))
        ship.lamp(f"nav_tail_{'port' if side < 0 else 'star'}", (side*1.5, y(.5), -.42), "#FF3A26", .4, 4, "nav")

    # wings: fixed body, two flaps, folding tips, heat panels in the top
    M = np.diag([-1.0, 1, 1, 1])
    hinge, tip = .80, 4
    for side, name in ((1, "right"), (-1, "left")):
        put = (lambda m: m) if side > 0 else (lambda m: m.moved(M))
        uv = lambda p, side=side: wreg[side < 0].uv(side*p[0], p[1])
        out.join(put(D.foil(WING[:tip], uv, 0, hinge)))
        out.join(put(D.foil([WING[0], D.mix(WING[1], WING[2], .35)], uv, hinge, 1)))
        f0, f1 = D.mix(WING[1], WING[2], .38), WING[tip-1]
        a, b = (np.asarray(s[0])+(np.asarray(s[1])-np.asarray(s[0]))*hinge for s in (f0, f1))
        piv, ax = (a+b)/2*(side, 1, 1), (b-a)*(side, 1, 1)*side
        flap = ship.part(f"flap_{name}", piv)
        flap.join(put(D.foil([f0, f1], uv, hinge+.012, 1)).at(*-piv))
        ship.moves(flap, f"flap_{name}", turn=-26, axis=ax)            # positive lifts the trailing edge
        p = np.array([side*3.75, y(1.8), -.95])
        t = ship.part(f"wingtip_{name}", p)
        t.join(put(D.foil(WING[tip-1:], uv)).at(*-p))
        t.join(P.nav_light("lightgreen" if side > 0 else "lightred", .045).turned("y", 90*side).at(*(np.array([side*4.98, y(1.35), -.90])-p)))
        ship.moves(t, "wingtips", turn=-82*side, axis="y")
        ship.lamp(f"nav_{name}", (side*5.05, y(1.35), -.9), "#54F08A" if side > 0 else "#FF3A26", .5, 5, "nav")
        for k, (x0, x1, s0, s1) in enumerate(((2.3, 2.95, 2.1, 3.3), (3.02, 3.62, 2.1, 2.95))):
            z = -.868 if k == 0 else -.855
            out.join(P.box(x1-x0-.06, s1-s0-.06, .012, pal("#6A2A1C", .5), 0, (side*(x0+x1)/2, y((s0+s1)/2), z-.01)))
            pn = ship.part(f"panel_{name}_{k+1}", (side*x0, y((s0+s1)/2), z+.012))
            pn.join(P.box(x1-x0, s1-s0, .02, WHITE, .006, (side*(x1-x0)/2, 0, 0)))
            if fine():
                for e in (-.3, .3):
                    pn.join(P.box(.07, .14, .03, GREY, .006, (side*.02, e, .005)))
            ship.moves(pn, "panels", turn=-74*side, axis="y")

    # fins with rudders
    for side, name, fr, bk in ((1, "right", freg, fpreg), (-1, "left", fpreg, freg)):
        fuv, buv = (lambda p, r=r: r.uv(p[1], p[2]) for r in (fr, bk))
        put = (lambda m: m) if side > 0 else (lambda m: m.moved(M))
        out.join(put(D.foil(FIN, fuv, 0, .70, edge=.13, under="paint", uv_under=buv)))
        for a, b in ((0, 1), (3, 4)):
            out.join(put(D.foil(FIN[a:b+1], fuv, .70, 1, under="paint", uv_under=buv)))
        a, b = (np.asarray(FIN[k][0])+(np.asarray(FIN[k][1])-np.asarray(FIN[k][0]))*.70 for k in (1, 3))
        piv = (a+b)/2*(side, 1, 1)
        r = ship.part(f"rudder_{name}", piv)
        r.join(put(D.foil(FIN[1:4], fuv, .715, 1, under="paint", uv_under=buv)).at(*-piv))
        ship.moves(r, f"rudder_{name}", turn=24, axis=(b-a)*(side, 1, 1))

    # lift engines in the belly, each behind a cover
    for i, (x, yy, z) in enumerate(LIFT):
        s = math.copysign(1, x)
        out.join(P.bell(.21, .16, hoops=2, n=24).at(x, yy, z-.10))
        out.join(P.lathe([(.25, -.17), (.27, -.13), (.27, .02)], DARK, 24).at(x, yy, z))
        ship.engine(f"engine_lift_{i+1}", (x, yy, z), (0, 0, -1), .21, "lift", .25, "lift")
        c = ship.part(f"cover_lift_{i+1}", (x-s*.27, yy, z-.185))
        c.join(P.box(.54, .56, .02, "tile", 0, (s*.27, 0, 0)))
        ship.moves(c, "lift", turn=96*s, axis="y")

    # thruster blocks: nose above and below the band, and beside the bells
    for port in (False, True):
        n = "port" if port else "star"
        for k, z in enumerate((-.12, -.78)):
            D.thruster(ship, HULL, f"engine_small_nose_{n}_{k+1}", 11.1, HULL.q_at(11.1, z, port), .12, .042)
        D.thruster(ship, HULL, f"engine_small_tail_{n}", 1.0, HULL.q_at(1.0, .55, port), .12, .042)
        if fine():                                               # hinge blocks at the collar
            for z in (-.30, -.62):
                out.join(P.box(.2, .13, .07, GREY, .012), D.on_hull(HULL, 11.97, HULL.q_at(11.97, z, port), .03))
            out.join(P.handle(.5, YELLOW), D.on_hull(HULL, 6.9, HULL.q_at(6.9, .25, port)))
            out.join(P.box(.12, .1, .05, "light", .012), D.on_hull(HULL, 10.95, HULL.q_at(10.95, -.05, port), .03))
    ship.engine("engine_small_nose_top", (0, y(11.7), .2), (0, 0, 1), .04, "small")
    ship.engine("engine_small_nose_under", (0, y(11.7), -1.12), (0, 0, -1), .04, "small")
    ship.engine("engine_small_brake", (0, y(13.95), -.49), (0, 1, 0), .04, "small")
    ship.lamp("landing_nose", (0, y(11), -1.15), "#FFF4E0", 3, 60, "landing", (0, .8, -.6))

    # roof: green dome, beacon, handrails, wipers
    if detail() < 2:
        out.join(P.lathe([(.38, 0), (.36, .08), (.25, .17), (.12, .21), (0, .22)], GREEN, 28).at(0, y(7.55), 1.36))
        out.join(P.lathe([(.44, 0), (.44, .04), (.38, .05)], STEEL, 28).at(0, y(7.55), 1.34))
        out.join(P.box(.5, .34, .05, GREY, .012, (.25, y(9.2), Z_ROOF+.09)))
        out.join(P.nav_light("lightamber", .06).at(-.35, y(9.1), Z_ROOF+.07))
    if fine():
        for x in (-.55, .55):
            out.join(P.handle(.9, YELLOW, .014, .06).turned("z", 90).at(x, y(5.6), HULL.point(5.6, HULL.q_at(5.6, 1.3))[2]))
        out.join(P.rod((-.2, y(3.6), 1.36), (-.2, y(3.45), 1.95), .012, DARK, 6))
        for x in (-.2, .55):
            out.join(P.rod((x, y(10.80), .56), (x+.10, y(10.42), 1.12), .01, BLACK, 6))
        q = HULL.q_at(3.9, -.3)
        out.join(P.window(.3, .3, STEEL, DARK, .03), D.on_hull(HULL, 3.4, HULL.q_at(3.4, .45), .01))
    ship.lamp("beacon", (-.35, y(9.1), Z_ROOF+.2), "#FFA23A", .5, 6, "nav")

    # wheels where the flight model puts them
    for name, x, yy, n in (("gear_nose", 0, 4.34, 2), ("gear_right", 1.26, -3.08, 1), ("gear_left", -1.26, -3.08, 1)):
        top = -1.12 if n == 2 else -1.01                        # high enough that the folded wheel clears the belly
        leg = ship.part(name, (x, yy, top))
        leg.join(P.gear_leg(top-GROUND, n, .24 if n == 1 else .19, .17 if n == 1 else .11, .05).turned("z", 180 if n == 2 else 0))   # links on the side that folds up
        ship.moves(leg, "gear", turn=88 if n == 2 else -88, axis="x", start=.35, rest=1)
        ship.foot(name, (x, yy, GROUND))
        for k, s in enumerate((-1, 1)):
            w, ln = (.17, 1.15) if n == 2 else (.16, 1.25)
            d = ship.part(f"{name}_door_{k+1}", (x+s*w, yy+(-.45 if n == 2 else .45)*1.0, -1.325))
            d.join(P.box(w, ln, .025, "tile", 0, (-s*w/2, 0, 0)))
            ship.moves(d, "gear", turn=-95*s, axis="y", end=.35)


def door(ship):
    reg = paint()[1]
    out, sill = ship.outside, HULL.point(7.675, DOOR[2])
    leaf = ship.part("door_entry", sill)
    leaf.join(HULL.patch(*DOOR, "paint", reg.uv).at(*-np.array(sill)))
    if detail() < 2:
        m = D.on_hull(HULL, 7.675, HULL.q_at(7.675, .5), .02)
        leaf.join(P.window(.4, .4, STEEL, "glass", .04), m)
        n = len(P.window(.4, .4, STEEL, "glass", .04).v)
        leaf.v[-n:] = [tuple(np.subtract(p, sill)) for p in leaf.v[-n:]]
        leaf.join(P.box(.26, .07, .05, RED, .01), chain(T(*-np.array(sill)), D.on_hull(HULL, 7.95, HULL.q_at(7.85, 0), .03)))
    ship.moves(leaf, "door_entry", slide=.16, axis="x", end=.15)
    ship.moves(leaf, "door_entry", slide=-1.12, axis="y", start=.15, end=.5)
    ship.door("door_entry", (sill[0], y(7.675), FLOOR), (.95, 2.0), ("cabin", "outside"), True, seconds=3)
    ship.solid((sill[0]-.05, y(7.675), .02), (.14, .95, 2.0), door="door_entry")

    # stair kept flat under the floor: slides out, then tips down to the ground
    rise, run = FLOOR-GROUND, 1.35                          # any steeper and a suited person catches the sill
    ln, ang = math.hypot(rise, run), math.degrees(math.atan2(rise, run))
    x0, w = 1.42, .78
    st = ship.part("door_entry_stair", (x0-ln+.06, y(7.675), FLOOR-.10))
    m = P.box(ln-.05, .035, .09, GREY, 0, (ln/2, -w/2, 0)).join(P.box(ln-.05, .035, .09, GREY, 0, (ln/2, w/2, 0)))
    for k in range(6):
        st_x = ln*(k+.6)/6
        m.join(P.box(.23, w-.03, .025, "grate", 0).turned("y", -ang).at(st_x, 0, .02) if detail() < 2 else P.box(.2, w, .02, DARK, 0, (st_x, 0, .02)))
    st.join(m)
    ship.moves(st, "door_entry", slide=ln-.06, axis="x", start=.45, end=.75)
    ship.moves(st, "door_entry", turn=ang, axis="y", start=.75, end=1)
    ship.solid((x0+run/2+.0, y(7.675), FLOOR-rise/2-.06), (ln+.12, w, .06), rot("y", ang), "ramp", "door_entry", "open")
    ship.solid((x0-.12, y(7.675), FLOOR-.05), (.4, w, .1), None, "floor", "door_entry", "open")
    ship.entry("entry", (x0+run+.9, y(7.675), GROUND), "door_entry")


def inside(ship):
    if detail():
        return
    ins, hw = ship.inside, HULL.half_width
    F = FLOOR
    # rooms: engineer's nook, cabin, cockpit
    rooms.room(ship, HULL, "engine", "Engineer's nook", 2.35, 3.95, F, CEIL, 0)
    rooms.room(ship, HULL, "cabin", "Cabin", 3.95, 8.3, F, CEIL, 0, holes=[DOOR]+WINDOWS, wall_mat="lining")
    rooms.partition(ship, HULL, 2.35, F, CEIL)
    rooms.partition(ship, HULL, 3.95, F, CEIL, [dict(name="door_engine", x=0, w=.82, h=1.98, joins=("engine", "cabin"), slide=-1, stripe=GREEN, airtight=True)])
    # open arch between cabin and cockpit
    rooms.partition(ship, HULL, 8.3, F, CEIL, [dict(name="arch", x=0, w=.95, h=2.0, joins=("cabin", "cockpit"), leaf=False)])

    # cockpit
    ins.join(rooms.floor(HULL, 8.3, STEP_AT, F, .11, "deck")).join(rooms.floor(HULL, STEP_AT, 10.75, F+STEP, .11, "deck")).join(rooms.wall(HULL, STEP_AT, F, F+STEP, .11, YELLOW, forward=False))
    ins.join(rooms.lining(HULL, 8.7, 10.6, F, .24, .11, "ribbed"))
    ins.join(rooms.wall(HULL, 10.75, F, .30, .1, "lining", forward=False))
    ship.room("cockpit", "Cockpit", (-1.15, y(8.3), F), (1.15, y(10.6), Z_ROOF-.02), 0)
    rooms.sheet(ship, (-1.5, y(8.3)), (1.5, y(10.75)), F-.06, .12)
    rooms.sheet(ship, (-1.5, y(STEP_AT)), (1.5, y(10.75)), F+STEP/2, STEP)
    ins.join(rooms.lining(HULL, 8.3, 8.7, F, .2, .11, "ribbed"))
    D.cove(ship, HULL, 2.35, 8.3, CEIL)
    C, F = F, F+STEP                                            # C is the cabin floor, F the cockpit's until the cabin starts
    for s in (-1, 1):
        ship.solid((s*1.42, y(9.6), .2), (.3, 2.2, 2.6))
        ship.solid((s*.95, y(10.62), .2), (.5, .3, 2.6), rot("z", 0))
    ship.solid((0, y(10.6), .2), (2.4, .3, 2.6))
    ship.solid((0, y(9.6), Z_ROOF+.06), (2.6, 2.4, .1), kind="roof")
    for s, role in ((-1, "pilot"), (1, "copilot")):                 # far enough apart to stand between them
        ins.join(D.pilot_seat().at(s*.63, y(9.27), F))
        ship.solid((s*.63, y(9.22), F+.35), (.55, .6, .7), kind="furniture")
        ship.seat(f"seat_{role}", (s*.63, y(9.27), F+.52), (s*.63, y(9.25), F+1.36), role)
        D.stick(ship, role, (s*.99, y(9.60), F+.70))
        ins.join(P.box(.14, .5, .06, DARK, .015, (s*1.03, y(9.52), F+.68)))
        ins.join(P.box(.05, .1, .7, DARK, 0, (s*1.05, y(9.52), F+.33)))
        D.grab(ship, (s*.97, y(8.6), 1.05), .3, rot("z", 90) @ rot("x", 90*0) @ rot("y", 180))
    D.dash(ship, ("main", "map", "load"), (0, y(10.10), F+.66), 1.72, .34, .46, floor=F)
    D.console(ship, (0, y(9.72), F), 2, .66, .56)
    ship.solid((0, y(9.72), F+.35), (.34, .66, .7), kind="furniture")
    ship.solid((0, y(10.22), F+.5), (1.75, .25, 1.0), kind="furniture")
    D.overhead(ship, (0, y(9.62), Z_ROOF-.12), .8, .42)
    ship.lamp("light_cockpit", (0, y(8.6), 1.25), "#FFE2B8", .45, 3.5, "cockpit")
    ins.join(P.strip_light(.5, .08).at(0, y(8.6), Z_ROOF-.02))
    if fine():
        ins.join(P.cyl(.04, .09, pal("#3C7C8C", .4), 12).at(.45, y(10.30), F+1.05))
        ins.join(D.plant().at(-.80, y(10.30), F+1.05))
        ins.join(P.box(.26, .2, .012, WHITE, 0, (.1, y(10.32), F+1.055)))
    for n, x, use in (("power", -.3, "power"), ("engines", 0, "engines"), ("gear", .3, "gear"), ("lights", .55, "lights"), ("panels", -.55, "panels")):
        ship.term(f"term_{n}", (x, y(10.08), F+.85), use, reach=1.3)

    F = C
    # cabin: bunks and hold racks to port, galley and door to starboard
    ins.join(D.against(HULL, 5.12, F, -1, D.bunk(1.95, .72, 2, .45, .92), .16))
    ship.solid((-1.02, y(5.12), F+1.0), (.78, 2.02, 2.0), kind="furniture")
    ins.join(D.against(HULL, 5.25, F, 1, D.galley(1.75, .5, upper=False), .16))
    ship.solid((1.10, y(5.25), F+.95), (.56, 1.8, 1.9), kind="furniture")
    ins.join(P.box(.42, .55, .04, "wood", .012, (-1.12, y(6.75), F+.74)))        # fold-down table under the window
    ins.join(P.box(.05, .5, .05, STEEL, 0, (-1.28, y(6.75), F+.70)))
    if fine():
        ins.join(P.cyl(.04, .09, RED, 10).at(-1.08, y(6.85), F+.76)).join(P.box(.2, .14, .012, BLACK, 0, (-1.1, y(6.62), F+.767)))
    ins.join(D.stool().at(-.72, y(6.75), F))
    ship.solid((-1.1, y(6.75), F+.6), (.46, .56, .4), kind="furniture")
    ins.join(D.against(HULL, 6.62, F, 1, D.locker(.5, .46, 1.88), .16))          # suit locker by the door
    ship.solid((1.12, y(6.62), F+.95), (.52, .5, 1.9), kind="furniture")
    ship.term("term_suits", (.88, y(6.62), F+1.1), "suit", (-1, 0, 0))
    for k, c in enumerate(("#2F5A47", "#B5602F")):                              # two crate places, strapped to port
        s = 7.28+k*.66
        if k == 0:
            ins.join(P.crate(c, .62, .58).at(-.98, y(s), F)).join(P.crate("#A39A84", .62, .58).at(-.98, y(s), F+.6))
        else:
            ins.join(P.crate(c, .62, .58).at(-.98, y(s), F))
        ship.solid((-.98, y(s), F+.6-.3*k), (.64, .64, 1.2-.6*k), kind="furniture")
        ship.crate_slot((-.98, y(s), F), .62)
    if fine():
        ins.join(P.tube([(-1.33, y(7.28), F+1.2), (-.66, y(7.28), F+1.21), (-.655, y(7.28), F+.02)], .012, YELLOW, 6, .03))
        ins.join(P.extinguisher().at(.95, y(8.22), F+.35))
        ins.join(D.curtain(.3, 1.0, ORANGE).turned("z", 90).at(1.24, y(6.28), F+.5))
        for s in (4.0, 6.3, 7.1, 8.24):                                          # hoop frames
            pts = [(hw(s, z, .15)*sd, y(s), z) for sd, zs in ((1, np.linspace(F, CEIL-.04, 7)), (-1, np.linspace(CEIL-.04, F, 7))) for z in zs]
            ins.join(P.tube(pts, .03, GREY, 6))
    D.strap_rail(ship, HULL, 6.2, 8.25, F+.95, sides=(-1,))
    D.ceiling_lights(ship, "cabin", .38, y(4.0), y(8.25), CEIL, 2.2, 1.0, .7)
    D.grab(ship, (1.28, y(7.12), F+1.25), .4, rot("y", 90) @ rot("x", 90))
    ins.join(D.sign("ENGINEER", .05), chain(T(.70, y(4.01), F+1.6)))
    ins.join(D.sign("WREN 42", .05), chain(T(.70, y(8.24), F+1.75), rot("z", 180)))
    ship.term("term_door", (1.1, y(8.22), F+1.25), "doors", (-1, 0, 0))
    ship.term("term_bunk", (-.7, y(5.12), F+.6), "bunk", (1, 0, 0))
    ship.term("term_galley", (.85, y(5.25), F+1.0), "kitchen", (-1, 0, 0))

    # engineer's nook: reactor aft, coolers, air, shield unit, fuses by the door
    ins.join(P.lathe([(.30, 0), (.36, .06), (.36, .95), (.28, 1.1), (.12, 1.16)], STEEL, 28, True, True).at(0, y(2.75), F+.12))
    ins.join(P.lathe([(.40, 0), (.42, .05), (.42, .10), (.40, .15)], YELLOW, 28).at(0, y(2.75), F+.5))
    if fine():
        ins.join(P.box(.3, .03, .2, "lightamber", .01, (0, y(3.10), F+.95)))
        for x in (-.2, .2):
            ins.join(P.tube([(x, y(2.75), F+1.2), (x, y(2.75), CEIL-.12), (x*3.2, y(2.55), CEIL-.12), (x*3.2, y(2.45), F+1.0)], .035, pal("#9C5C38", .4, .8), 8, .1))
    ship.solid((0, y(2.75), F+.65), (.75, .75, 1.3), kind="furniture")
    for side, s, name, col in ((1, 2.75, "cooler", "#A9B4B6"), (-1, 2.75, "shield", "#B9B39E"), (1, 3.42, "air", "#C9C5BB")):
        ins.join(D.against(HULL, s, F, side, D.unit(.58, .42, .95, col), .2))
        ship.solid((side*1.08, y(s), F+.55), (.5, .6, 1.1), kind="furniture")
        ship.term(f"term_{name}", (side*.8, y(s), F+.8), name, (-side, 0, 0))
    ins.join(D.against(HULL, 3.42, F, -1, D.fuse_shelf(8, .55), .2))
    ship.term("term_fuses", (-1.05, y(3.42), F+1.3), "fuses", (1, 0, 0))
    ship.term("term_reactor", (0, y(3.12), F+.9), "reactor", (0, 1, 0))
    ins.join(P.strip_light(.9, .1).at(0, y(3.4), CEIL))
    ship.lamp("light_engine", (0, y(3.4), CEIL-.2), "#FFE2B8", .5, 3.5)


def build():
    ship = Ship("wren", "Dray & Sons", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas = paint()[0]
    outside(ship)
    door(ship)
    inside(ship)
    ship.mark("cam_belly", (0, 0, -1.42))                    # the hand-landing view looks straight down from here
    ship.mark("nose", (0, y(14), -.49))
    ship.shape("hull", [HULL.point(s, q) for s in (SKIN0, 2, 8.5, 10.4, 12, 13.6) for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    ship.shape("cab", [(sx*x, yy, z) for x, yy in ROOF for sx in (1, -1) for z in (.3, Z_ROOF+.07)])
    for sd, n in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{n}", [(sd*p[0], p[1], p[2]+dz) for sec in (WING[0], WING[2], WING[4], WING[6]) for p in sec[:2] for dz in (-.1, .1)])
        ship.shape(f"fin_{n}", [(sd*(p[0]+dx), p[1], p[2]) for sec in (FIN[0], FIN[2], FIN[4]) for p in sec[:2] for dx in (-.05, .05)])
    return ship
