"""Harrow Slow Lorry, 205 m container freighter. A bow block to live in, ten bays of boxes, and a stern full of rockets."""
import functools
import math
import numpy as np
from shipkit import guns, Ship, T, chain, detail, fine, prims as P, rot
from shipkit.mats import DARK, RED, STEEL, pal
from shipkit.mesh import Mesh
from shipkit.paint import Region
from drudge import harrow as H
from fry.grown import slim
from . import inside
from .plan import *

PPM = 38                                                         # paint, pixels a metre
COLORS = ["#7C4231", "#40596D", "#50664F", "#7B7A72", "#B4AE9D", "#A5823A", "#6B3A2C", "#5F6B70"]
RIBS_BOW, RIBS_STERN = [S(y) for y in (68, 73, 78, 83)], [S(y) for y in (-86, -81, -76, -71, -66)]
Z0 = -11.9                                                       # containers stand here


H.colours(BOW, [(S(64), S(96), H.SIDE, 0, .42), (S(83), S(96), H.SIDE, .8, 1), (S(64), S(68), H.SIDE, .42, 1),
                (S(73), S(83), H.SHOULDER, 0, 1), (S(64), S(83), H.ROOF, 0, 1)], S(98.5))
H.colours(STERN, [(S(-92), S(-81), H.SIDE, 0, 1), (S(-76), S(-63), H.SIDE, 0, .5), (S(-86), S(-71), H.ROOF, 0, 1)])


@functools.cache
def paint():
    at = H.picture((4096, 4096), 21, PPM)
    bow = at.region(1470, 4080, a=(BOW.s0, BOW.s1), b=(0, 1))
    stern = at.region(1110, 4080, a=(STERN.s0, STERN.s1), b=(0, 1))
    H.paint_hull(bow, BOW, RIBS_BOW, 5)
    H.paint_hull(stern, STERN, RIBS_STERN, 8)
    # everything else shares one sheet, measured in its own pixels
    sheet = at.region(1400, 4080, a=(0, 1400), b=(0, 4080))
    def sub(x, y, w, h, a, b):
        return Region(at, sheet.x+x, sheet.y+y, w, h, a, b)
    boxes = []
    for i, c in enumerate(COLORS):
        side, end = sub(0, i*216, 860, 210, (0, 12), (0, 3)), sub(870, i*216, 210, 210, (0, 3), (0, 3))
        for r, wide in ((side, 12), (end, 3)):
            r.fill(c, rough=.62)
            for k in np.arange(.2, wide-.1, .3):
                r.line([(k, .16), (k, 2.84)], 7, "#000000", alpha=.13, height=-28)
                r.line([(k+.11, .16), (k+.11, 2.84)], 2.5, "#FFFFFF", alpha=.08)
            for b0, b1 in ((0, .15), (2.85, 3)):
                r.rect(0, b0, wide, b1, "#24211E", alpha=.55)
            for a0 in (0, wide-.15):
                r.rect(a0, 0, a0+.15, 3, "#24211E", alpha=.5)
            H.rust(r, 0, 0, wide, 3, .13, "#5E3218", 60+i+wide, 1.2, run=1)
            H.rust(r, 0, 0, wide, 3, .07, "#3C2010", 90+i+wide, .4)
        ink = "#E0DACA" if i != 4 else "#2A2724"
        side.text(("HARROW", "ORU ICE", "", "CORRIN", "VANTRY", "HARROW", "", "UNION")[i], 3.2, 1.75, 62, ink, tracking=6, alpha=.7)
        side.text(f"{4127+i*731} {i+2}", 10.3, 2.35, 26, ink, alpha=.75)
        for x in (.9, 2.1):
            end.line([(x, .2), (x, 2.8)], 5, "#8C867B", metal=.6)
        end.line([(1.5, .1), (1.5, 2.9)], 3, "#14110F", height=-12)
        boxes.append((side, end))
    front = sub(0, 2340, 720, 460, (-9.4, 9.4), (-13.1, -1.9))   # the blunt bow plate
    front.tiles(-9.4, -13.1, 9.4, -1.9, 34, "#2A2826", .06)
    front.rect(-7.6, -7, 7.6, -4.6, H.GRY)
    front.panels([-7.6, -5, -2.5, 0, 2.5, 5, 7.6], [-7, -5.8, -4.6], tone=.05, rivet=True)
    H.rust(front, -7.6, -7, 7.6, -4.6, .2, seed=12)
    strips = []                                                  # weathered outer faces of the runners, 45 m each
    for i in range(3):
        r = sub(0, 2830+i*140, 1390, 130, (0, 45), (0, 3.6))
        r.fill(H.YEL if i != 1 else H.GRY)
        r.panels(np.arange(0, 45.1, 2.5), [0, 1.8, 3.6], tone=.06, rivet=True, skip=.1)
        for a, b in (((4, 12), (26, 31)), ((8, 13), (30, 40)), ((0, 5), (18, 27)))[i]:
            r.rect(a, 0, b, 3.6, H.GRY if i != 1 else H.YEL)
            r.seam([(a, 0), (a, 3.6)], 2)
            r.seam([(b, 0), (b, 3.6)], 2)
        H.rust(r, 0, 0, 45, 3.6, .16, "#6B4420", 200+i, 1.5)
        H.rust(r, 0, 0, 45, 3.6, .08, "#472312", 210+i, .5, run=1)
        H.drips(r, [(float(a), 3.4) for a in at.rng.uniform(0, 45, 50)], 1.8)
        r.chips(0, 0, 45, 3.6, 260, "#4A4642", 2.2)
        strips.append(r)
    return at, bow, stern, boxes, front, strips


def on_x(o, m, sd, x, y, z):
    """Hang something drawn on z = 0 facing +Z on an upright plane at x that looks outwards on side sd."""
    o.join(m, chain(T(sd*x, y, z), rot("z", 90*sd), rot("x", 90)))


def markings(ship):
    """Lettering and warning bars, as shapes on the paint."""
    o = ship.outside
    for port in (False, True):
        sd = -1 if port else 1
        H.say(ship, BOW, "HARROW", S(89.6), BOW.face(H.SIDE, .40, port), port, 1.75, out=.0055)
        H.say(ship, BOW, "SLOW LORRY", S(89.6), BOW.face(H.SIDE, .23, port), port, 1.0, out=.0055)
        H.say(ship, STERN, "SL 205", S(-73.5), STERN.face(H.SIDE, .72, port), port, 1.15, out=.0055)
        H.warn(ship, BOW, S(80), BOW.face(H.SIDE, .528, port), 31.6, .62, port, 1.2, out=.0055)
        H.warn(ship, STERN, S(-77.5), STERN.face(H.SIDE, .965, port), 28.6, .72, port, 1.2, out=.0055)
        if detail() < 2:
            for y, t, h in ((-40.1, "HARROW", .80), (-5.7, "NO STEP", .42), (5.7, "KEEP CLEAR", .42), (57.3, "SLOW LORRY", .50)):      # between the runner's ribs
                on_x(o, H.words(t, h), sd, RUN["x1"]+.017, y, -8.6)
    if detail() < 2:
        o.join(H.stripes(15.8, .9, 1.1, H.INK), chain(T(0, 102.5055, -7.6), rot("z", 180), rot("x", 90)))


def face(reg, p, q=None):
    return H.quad(p, "paint", reg)


def load(bay):
    """Which places in a bay hold a container, and which colour. Repeatable, uneven on top like a real load."""
    r = np.random.default_rng(300+bay)
    full = np.ones((8, 7), bool)
    full[:, 6] = r.random(8) < .45
    if bay in (3, 7):
        full[r.integers(0, 6):, 5:] = False
    return full, r.integers(0, len(COLORS), (8, 7))


def containers(ship, boxes):
    w, ln, h = BOX
    for b in range(BAYS):
        p = ship.part(f"cargo_bay_{b+1}", (0, BAY0+PITCH*(b+.5), Z0))
        full, col = load(b)
        for i in range(8):
            for k in range(7):
                if not full[i, k]:
                    continue
                x0, x1 = (i-4)*(w+.03), (i-4)*(w+.03)+w
                z0, z1, y0, y1 = k*(h+.05), k*(h+.05)+h, -ln/2, ln/2
                side, end = boxes[col[i, k]]
                gone = lambda a, c: not (0 <= a < 8 and 0 <= c < 7 and full[a, c])
                lid = z1
                if not gone(i, k+1):                             # no slits to look in through between neighbours
                    z1 += .05
                if not gone(i+1, k):
                    x1 += .03
                if gone(i+1, k):
                    p.join(face(side, [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]))
                if gone(i-1, k):
                    p.join(face(side, [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]))
                if gone(i, k+1):
                    p.join(face(side, [(x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, y0, z1)]))
                if detail() < 2 or b in (0, BAYS-1):
                    if k > 1 or b == BAYS-1:
                        p.join(face(end, [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]))
                        p.join(face(end, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]))
                if fine() and k and (k > 1 or b == BAYS-1) and (i in (0, 7) or gone(i, k+1)):       # corner castings
                    for x in (x0, x0+w):
                        for y in (y0, y1):
                            p.join(P.box(.2, .22, .2, DARK, 0, (x+(.08 if x == x0 else -.08)*1, y, lid-.08)))


def bays(ship):
    """The open part between the blocks: tray, low side walls, yellow uprights and the crane's rails."""
    o = ship.outside
    o.join(TRAY.body(lambda s, q: "tile" if min(q, 1-q) < TRAY.face(2) else H.GREYWALL, step=12))
    for sd in (1, -1):
        o.join(P.box(.5, 127, 6.2, H.GREYWALL, 0, (sd*12.75, .5, -9.1)))
        for b in range(BAYS+1):
            y = BAY0+PITCH*b
            o.join(H.beam((sd*12.72, y, -12), (sd*12.72, y, 6.2), .55, .62, H.YELLOW))
            if detail() < 2:
                o.join(P.box(.05, .7, 5.6, DARK, 0, (sd*13.02, y, .5)))
                o.join(P.box(.5, 1.5, .5, DARK, .03, (sd*12.8, y, -5.7)))
                o.join(P.box(.12, .34, .2, "light", 0, (sd*13.04, y, 4.6)))
            if b < BAYS and fine():                              # tie rods across each bay
                y1 = y+PITCH
                for a, c in ((y, y1), (y1, y)):
                    o.join(P.rod((sd*12.62, a, -5.6), (sd*12.62, c, -.2), .05, STEEL, 6))
        for z, t in ((6.35, .4), (.0, .3)):                      # crane rail and waist rail
            o.join(P.box(t, 127, t, H.YELLOW, 0, (sd*12.72, .5, z)))
    for b in range(BAYS+1):                                      # cross members between the stacks
        y = BAY0+PITCH*b
        if detail() < 2:
            o.join(P.box(25, .3, .3, H.YELLOW, 0, (0, y, -11.7)))


def runners(ship, strips):
    o = ship.outside
    for sd in (1, -1):
        H.runner(ship, **RUN, side=sd, lifts=[(LIFT_X, y) for y in LIFT_Y], feet=[(FOOT_X, y) for y in FOOT_Y],
                 r=LIFT_R, pad=2.9, taper=2.6, chine=2.2)          # the slope starts past the last lift well
        x1, zt = RUN["x1"], RUN["z1"]
        H.walkway(ship, [(13.0, 74.6), (x1-1.2, 74.6), (x1-1.2, -74.6), (13.0, -74.6)], zt, sd, posts=(2.0 if fine() else 6))
        if detail() < 2:
            for y in np.arange(-70, 71, 20):                     # lockers, valves and lamps along the walkway
                o.join(P.box(1.1, 2.6, 1.3, H.GREYWALL, .04, (sd*24.6, y, zt+.65)))
                o.join(P.box(.5, 1.4, .8, RED, .04, (sd*24.7, y+3.2, zt+.4)))
                o.join(P.box(.06, .5, .22, "light", 0, (sd*(x1+.05), y+4, zt-1.4)))
        if fine():
            for z, r, m in ((zt+.35, .2, H.LAG), (zt+.8, .14, H.PIPERED), (zt+1.15, .1, STEEL)):
                o.join(H.pipe([(sd*12.98, -64.7, z), (sd*13.45, -64.7, z), (sd*13.45, 64.8, z), (sd*12.98, 64.8, z)], r, m, 6.2, corner=.3))
        for i, y in enumerate((-67.5, -22.5, 22.5)):             # painted outer face
            x = sd*(x1+.012)
            p = [(x, y, -10.36), (x, y+45, -10.36), (x, y+45, -6.9), (x, y, -6.9)]
            o.join(face(strips[i], p if sd > 0 else [p[1], p[0], p[3], p[2]]))
        if detail() < 2:                                         # what stands on the runner: pump houses and leg tops
            for y in LIFT_Y:
                pump_house(o, sd, sd*16.9, y, zt)
            for y in FOOT_Y:
                o.join(P.box(3.6, 3.6, 2.2, H.YPLATE, .1, (sd*FOOT_X, y, zt+1.1)))
                o.join(P.box(3.9, 3.9, .25, H.YELLOW, .05, (sd*FOOT_X, y, zt+2.3)))
                o.join(P.cyl(.9, .7, "darkmetal", 12).at(sd*FOOT_X, y, zt+2.4))
            for z0, y0, m in ((zt+.03, 0, H.YELLOW),):
                o.join(P.box(.16, 149, .02, m, 0, (sd*22.6, y0, z0)))
        for i, y in enumerate(LIFT_Y):
            H.lift_engine(ship, i*2+(1 if sd > 0 else 2), sd*LIFT_X, y, RUN["z0"], LIFT_R,
                          tuck=(y > 0)-(y < 0) if abs(y) > 70 else 0)        # the end ones have no room outboard
        for i, y in enumerate(FOOT_Y):
            n = f"gear_{('aft', 'mid', 'fore')[i]}_{'right' if sd > 0 else 'left'}"
            H.leg(ship, n, sd*FOOT_X, y, RUN["z0"], GROUND, RUN["z1"]-RUN["z0"], pad=2.9, strut=.85)


def pump_house(o, sd, x, y, z):
    """Fuel pumps for one lift engine, on the runner above it."""
    o.join(P.box(6.2, 8.4, 1.9, H.GREYWALL, .12, (x, y, z+.95)))
    o.join(P.box(5.0, 5.4, .7, H.YPLATE, .1, (x, y, z+2.2)))
    for k in (-1, 0, 1):
        o.join(P.box(6.5, .3, 2.1, H.YELLOW, .03, (x, y+k*4.16, z+1.02)))
    if fine():
        for k in range(6):
            o.join(P.box(.12, 3.0, .12, DARK, 0, (x+sd*3.16, y-2, z+.45+.22*k)))
        o.join(P.box(.1, 1.0, 2.0*.9, H.OLIVE, .02, (x+sd*3.14, y+2, z+.92)))
        o.join(P.nav_light("lightamber", .1).at(x, y+2.2, z+2.55))
    for k in (-1, 1):
        o.join(P.tube([(x-sd*1.2, y+k*1.6, z+2.4), (x-sd*1.2, y+k*1.6, z+3.0), (x-sd*2.2, y+k*1.6, z+3.0), (x-sd*2.2, y+k*1.6, z+1.8)], .22, STEEL, 10, .4))


def end_plate(o, hull, s, aft):
    """End of a block above the tray. Open below, where the corridor passes through."""
    top = [p for p in (hull.point(s, q) for q in hull.corners()[:-1]) if p[2] > -12]
    v = [(13, s-O, -12.2)]+top+[(-13, s-O, -12.2)]
    ids = tuple(range(len(v)))
    o.add(v, [ids if aft else ids[::-1]], H.GREYWALL)


def windows(hull, side, y, z, w, h):
    q0, q1 = sorted((hull.q_at(S(y), z-h/2, side < 0), hull.q_at(S(y), z+h/2, side < 0)))
    return (S(y-w/2), S(y+w/2), q0, q1)


def lit(o, x, y, z, sd, w=.95, h=.8, mat="lightwarm"):
    """A lit window that has no room behind it: frame and pane on a side wall."""
    o.join(P.box(.1, w+.24, h+.24, DARK, .02, (x, y, z)))
    o.join(P.box(.04, w, h, mat, 0, (x+sd*.055, y, z)))


def jamb(o, sd, s0, s1, q0, q1):
    """Square way from a hole in the bow's side wall to the room behind it, with a pane in it."""
    c = [BOW.point(s, q, 0) for s, q in ((s0, q0), (s1, q0), (s1, q1), (s0, q1))]
    at = lambda x: [(sd*x, p[1], p[2]) for p in sorted(c, key=lambda p: (p[2] > c[0][2]/2+c[2][2]/2, p[1]))]
    a, b, d, e = at(13)
    f, g, h, i = at(WALL_X)
    way = [(a, b, g, f), (b, e, i, g), (e, d, h, i), (d, a, f, h)]
    o.add([p for w in way for p in w], [tuple(range(4*k, 4*k+4))[::sd] for k in range(4)], H.PLATE)
    a, b, d, e = at(12.88)
    o.add([a, b, e, d], [(0, 1, 2, 3)[::sd]], "glass")


def bow(ship, reg, front):
    o = ship.outside
    qa = BOW.face(H.BELLY, RAMP["half"]/10)
    ramp = [(S(RAMP["y"]), S(RAMP["y"]+RAMP["long"]), 0, qa), (S(RAMP["y"]), S(RAMP["y"]+RAMP["long"]), 1-qa, 1)]
    glass = [windows(BOW, sd, y, z, WW, WH) for sd, y, z in WINDOWS]
    t = BOW.face(H.ROOF, .28)                                    # open under the tower, where the stair goes up
    o.join(BOW.body("paint", reg.uv, ramp+glass+[(S(68.4), S(91.6), t, .5), (S(68.4), S(91.6), .5, 1-t)], step=4))
    for h, (sd, y, z) in zip(glass, WINDOWS):
        jamb(o, sd, *h)
        if z > 0:                                                # the upper strake crosses the top of these
            o.join(P.box(.08, WW, .22, H.PLATE, 0, (sd*12.95, y, .86)))
        if detail() < 2:
            p = BOW.point((h[0]+h[1])/2, (h[2]+h[3])/2, 0)
            f = chain(T(sd*13, p[1], p[2]), rot("z", sd*90), rot("x", 90))
            o.join(P.ring(P.rounded(WW+.3, WH+.3, .08, 1), P.rounded(WW, WH, .04, 1), -.02, .09, H.YELLOW), f)
    x0, y0, y1 = RAMP["half"], RAMP["y"], RAMP["y"]+RAMP["long"]
    for a, b in (((x0, y0), (x0, y1)), ((x0, y1), (-x0, y1)), ((-x0, y1), (-x0, y0)), ((-x0, y0), (x0, y0))):
        o.add([(*a, BELLY), (*b, BELLY), (*b, HOLD_Z), (*a, HOLD_Z)], [(3, 2, 1, 0)], H.YELLOW)
    end_plate(o, BOW, BOW.s0, True)
    v = [BOW.point(BOW.s1, q) for q in BOW.corners()[:-1]]
    o.add(v, [tuple(range(len(v)))[::-1]], "paint", [[front.uv(p[0]*-1, p[2]) for p in v[::-1]]])
    for s in RIBS_BOW:
        for a, b in ((BOW.face(H.SIDE), BOW.face(H.ROOF, .2)), (BOW.face(H.ROOF, .2, True), BOW.face(H.SIDE, 0, True))):
            o.join(H.hoop(BOW, s, a, b, .5, .3, H.YELLOW if s != RIBS_BOW[2] else H.PLATE, 1.6))
    for t in (0, 1):
        for port in (False, True):
            o.join(H.strake(BOW, S(64), S(96), BOW.face(H.SIDE, t, port), .5, .18, H.YELLOW, 40))
    if detail() < 2:
        for port in (False, True):                               # pressed bars on the lower side panels
            for a, b in zip([S(64)]+RIBS_BOW[:-1], RIBS_BOW):
                o.join(H.ribs_on(BOW, a, b, H.SIDE, port, 3, .06, .2, .24, .13, H.PLATE, .7))
        for sd in (1, -1):
            for z in (-4.5+1.05, -.5+1.05):
                for y in (65.5, 67, 70, 71.5, 74.8)+((76.4, 79.6, 81.4) if sd < 0 else ()):
                    lit(o, sd*13.03, y, z, sd)
        for sd in (1, -1):                                       # head lamps, eyebrow windows and tow eyes on the bow plate
            for x in (5.6, 6.9):
                o.join(P.box(1.1, .55, .08, H.CAST, .01, (sd*x, 102.75, -9.78))).join(H.scaled(H.work_lamp(.38, .22), 2.4).at(sd*x, 102.72, -9.74))
            o.join(P.box(1.0, .14, 1.0, H.CAST, .03, (sd*4, 102.55, -11.3))).join(H.torus(.34, .09, STEEL, 14, 8).turned("y", 90).at(sd*4, 102.84, -11.3))
            o.join(H.bolts([(a, q, 0) for a in (-.4, .4) for q in (-.4, .4)], .05, .03).turned("x", -90).at(sd*4, 102.62, -11.3)) if fine() else None
        o.join(P.lathe([(1.7, 0), (1.7, .1), (1.35, .1), (1.25, .02)], "bare", 28).turned("x", -90).at(0, 102.45, -10.2))
        o.join(P.cyl(1.24, .06, H.PLATE, 24).turned("x", -90).at(0, 102.45, -10.2))
    # loading door on each side, painted over long ago, and a ladder up the side
    if fine():
        for sd in (1, -1):
            side_ladder(o, sd, 66.25)
    H.small_thrusters(ship, BOW, [(S(93), BOW.face(H.SIDE, t, p)) for t in (.09, .7) for p in (False, True)], .3, .85)
    tower(ship)


def side_ladder(o, sd, y, w=.5):
    """From the walkway up the side and over the shoulder to the roof."""
    way = [(13.35, RUN["z1"]-.01), (13.35, 1.17), (10.2, 5.37), (9.6, 5.37), (9.6, 4.98)]
    for a in (-w/2, w/2):
        o.join(P.tube([(sd*x, y+a, z) for x, z in way], .03, H.YELLOW, 6, .12))
        for x, z, u, v in ((13.35, -4.6, 1, 0), (13.35, -2.2, 1, 0), (13.35, .2, 1, 0), (12.56, 2.22, .8, .6), (11.0, 4.30, .8, .6)):
            o.join(P.rod((sd*x, y+a, z), (sd*(x-.36*u), y+a, z-.36*v), .025, H.YELLOW, 6))
    for (x0, z0), (x1, z1) in zip(way[:2], way[1:3]):
        ln = math.hypot(x1-x0, z1-z0)
        for d in np.arange(.32, ln-.05, .33):
            x, z = x0+(x1-x0)*d/ln, z0+(z1-z0)*d/ln
            o.join(P.rod((sd*x, y-w/2, z), (sd*x, y+w/2, z), .018, H.YELLOW, 6))


def wall(o, a, b, z0, z1, mat, holes=(), out=1):
    """Upright wall from plan point a to b (outside on the right of a to b). holes: (u0, z0, u1, z1), u from a."""
    a, b = np.array(a, float), np.array(b, float)
    ln = np.linalg.norm(b-a)
    for u0, c0, u1, c1 in H.cells(0, z0, ln, z1, holes):
        p, q = a+(b-a)*u0/ln, a+(b-a)*u1/ln
        o.add([(*p, c0), (*q, c0), (*q, c1), (*p, c1)], [(0, 1, 2, 3)], mat)


def tower(ship):
    """Two steps of bridge tower with a raked window band."""
    o = ship.outside
    c, s = 1.2, 7.8
    y0, y1 = 67.5, 92.6
    ring = [(s, y0+c), (s, y1-c), (s-c, y1), (-s+c, y1), (-s, y1-c), (-s, y0+c), (-s+c, y0), (s-c, y0)]
    X, ya, yb, zb, zt = BRIDGE["x"]+.5, 68.8, BRIDGE["y1"]+.35, 7.1, 10.8
    inner = [(X, ya+.02), (X, yb-.02), (X-.02, yb), (-X+.02, yb), (-X, yb-.02), (-X, ya+.02), (-X+.02, ya), (X-.02, ya)]
    for p, q in zip(ring, ring[1:]+ring[:1]):
        wall(o, p, q, 4.8, 7.0, H.GREYWALL)
    o.join(P.ring([(x*1.02, 80+(y-80)*1.015) for x, y in ring], inner, 6.8, zb, H.YPLATE))
    z0, z1 = 7.5+BRIDGE["sill"], 7.5+BRIDGE["top"]
    rake = 1.0                                                   # window heads lean out this far
    side = (84.2, 91.2)
    wall(o, (X, ya), (X, yb), zb, zt, H.YPLATE, [(side[0]-ya, z0+.45, side[1]-ya, z1)])
    wall(o, (-X, yb), (-X, ya), zb, zt, H.YPLATE, [(yb-side[1], z0+.45, yb-side[0], z1)])
    wall(o, (-X, ya), (X, ya), zb, zt, H.GREYWALL)
    wall(o, (X, yb), (-X, yb), zb, z0, H.YPLATE)
    for sd in (1, -1):                                           # cheeks beside the raked band
        t = [(sd*X, yb, z0), (sd*X, yb+rake, z1), (sd*X, yb+rake, zt), (sd*X, yb, zt)]
        o.add(t, [(0, 1, 2, 3) if sd > 0 else (3, 2, 1, 0)], H.YPLATE)
        t = [(sd*X, yb, z0), (sd*(X-.6), yb, z0), (sd*(X-.6), yb+rake, z1), (sd*X, yb+rake, z1)]
        o.add(t, [(0, 1, 2, 3) if sd > 0 else (3, 2, 1, 0)], H.YPLATE)
    o.add([(X, yb+rake, z1), (-X, yb+rake, z1), (-X, yb+rake, zt), (X, yb+rake, zt)], [(0, 1, 2, 3)], H.YPLATE)
    n, half = 7, BRIDGE["x"]-.1
    g = Mesh().add([(half, yb-.02, z0), (-half, yb-.02, z0), (-half, yb+rake-.02, z1), (half, yb+rake-.02, z1)], [(0, 1, 2, 3)], "glass")
    o.join(g)
    for i in range(n+1):
        x = -half+2*half*i/n
        o.join(H.beam((x, yb, z0-.05), (x, yb+rake, z1+.05), .13, .2, H.YELLOW))
    for z, y in ((z0, yb), (z1, yb+rake)):
        o.join(P.box(2*X, .24, .16, H.YELLOW, .02, (0, y, z)))
    # inside faces of the band, joining it to the bridge's square opening
    yi = BRIDGE["y1"]
    for p in ([(-half, yi, z0), (half, yi, z0), (half, yb, z0), (-half, yb, z0)], [(half, yi, z1), (-half, yi, z1), (-half, yb+rake, z1), (half, yb+rake, z1)]):
        o.add(p, [(0, 1, 2, 3)], H.DULL)
    for sd in (1, -1):
        p = [(sd*half, yi, z0), (sd*half, yb, z0), (sd*half, yb+rake, z1), (sd*half, yi, z1)]
        o.add(p, [(3, 2, 1, 0) if sd > 0 else (0, 1, 2, 3)], H.DULL)
        # side windows: pane, bars and reveal
        a, b, lo, hi = *side, z0+.45, z1
        o.add([(sd*(X-.05), a, lo), (sd*(X-.05), b, lo), (sd*(X-.05), b, hi), (sd*(X-.05), a, hi)], [(0, 1, 2, 3) if sd > 0 else (3, 2, 1, 0)], "glass")
        xi, xo = sd*BRIDGE["x"], sd*X
        r = [((a, lo), (b, lo)), ((b, lo), (b, hi)), ((b, hi), (a, hi)), ((a, hi), (a, lo))]
        for (ya_, za), (yb_, zb_) in r:
            q = [(xi, ya_, za), (xo, ya_, za), (xo, yb_, zb_), (xi, yb_, zb_)]
            o.add(q, [(0, 1, 2, 3) if sd > 0 else (3, 2, 1, 0)], H.DULL)
        for i in range(5):
            o.join(P.box(.16, .14, hi-lo, H.YELLOW, .01, (xo, a+(b-a)*i/4, (lo+hi)/2)))
        for z in (lo, hi):
            o.join(P.box(.18, b-a+.14, .14, H.YELLOW, .01, (xo, (a+b)/2, z)))
        if detail() < 2:
            g = P.box(8.6, 1.3, .05, H.YELLOW, .01, (0, 0, .025)).join(P.box(8.4, 1.1, .012, H.INK, 0, (0, 0, .056))).join(H.words("SLOW LORRY", .74, H.YELLOW).at(0, 0, .068))
            on_x(o, g.join(H.bolts([(a*4.24, q*.59, .05) for a in (-1, -.5, 0, .5, 1) for q in (-1, 1)], .025, .014)), sd, X, 78.2, 8.9)
    # roof
    o.join(P.slab([(X+.25, ya-.25), (X+.25, yb+rake+.7), (-X-.25, yb+rake+.7), (-X-.25, ya-.25)], zt, zt+.28, H.YPLATE, H.YELLOW))
    zr = zt+.28
    o.join(H.light_bar(8, .7, .4, .5).at(0, yb+rake+.3, zr))
    for x, y, h, r in ((4.6, 71, 21-zr, .16), (-4.6, 71, 8.2, .13), (-3.2, 74, 5.5, .1)):
        o.join(P.cyl(r, h, STEEL, 8, r2=r*.35).at(x, y, zr))
        o.join(P.nav_light("lightred", .1 if h < 9 else .08).at(x, y, zr+h-.09))
    if detail() < 2:
        for k in range(4):
            o.join(P.box(2.4-.4*k, .07, .07, STEEL, 0, (4.6, 71, zr+4+1.3*k)))
        for sd in (1, -1):
            o.join(P.box(.05, .7, 1.3, DARK, .02, (sd*(X+1.2), yb+.4, 9.0)))
            o.join(P.rod((sd*X, yb+.2, 9.8), (sd*(X+1.2), yb+.4, 9.5), .04, DARK, 6))
        for rail in ([(X, 80), (X, 90), (-X, 90)], [(-X, 90), (-X, ya), (X, ya)], [(X, ya), (X, 80)]):      # one corner each: a tube twists in more
            H.walkway(ship, rail, zr, 1, 3)
        for sd in (1, -1):                                       # none in front, where it would cross the pilot's view
            H.walkway(ship, [(s-.2, y0+.9), (s-.2, y1-1.2), (s-1.3, y1-.15), (4.6, y1-.15)], 7.1, sd, 3)
    # dish
    dish = P.lathe([(0, 0), (.9, .16), (1.7, .55), (2.2, 1.05)], H.PLATE, 28)
    dish.join(P.lathe([(0, .08), (.9, .24), (1.7, .63), (2.2, 1.05)], pal("#B9B4A8", .5), 28).flipped())
    dish.join(P.cyl(.16, .30, H.CAST, 12, r2=.10).at(0, 0, 1.62))
    for k in range(3):                                           # stays that hold the horn over the bowl
        c, q = math.cos(2.09*k), math.sin(2.09*k)
        dish.join(P.rod((1.9*c, 1.9*q, .75), (.10*c, .10*q, 1.72), .035, DARK, 8))
    o.join(dish, chain(T(1.2, 76, zr+1.9), rot("z", 30), rot("x", 50))).join(P.box(.9, .9, .5, H.CAST, .05, (1.2, 76, zr+1.75)))
    o.join(P.cyl(.35, 1.8, H.YELLOW, 12).at(1.2, 76, zr))
    if fine():
        o.join(P.box(3, 2.4, 1.3, H.GREYWALL, .05, (-2.5, 79, zr+.65)))
        o.join(P.box(2, 3.4, .8, H.GREYWALL, .05, (-4.6, 82.5, zr+.4)))
        for sd in (-1, 1):                                       # louvres and lifting eyes on the roof plant
            o.join(H.on_side(H.scaled(H.louvre(1.0, .50), 1.6), sd).at(-2.5+1.5*sd, 79, zr+.62)).join(H.on_side(H.scaled(H.louvre(1.4, .34), 1.6), sd).at(-4.6+1.0*sd, 82.5, zr+.40))
        for q in (78.2, 79.8):
            o.join(P.lathe([(.55, 0), (.55, .16), (.48, .18), (.46, .06), (0, .05)], H.CAST, 18).at(-2.5, q-.0, zr+1.3))


def ramp(ship):
    """Belly door that hinges down to the ground: black heat plate below, cleats on top."""
    hw, ln, y, turn = RAMP["half"], RAMP["long"], RAMP["y"], RAMP["turn"]
    z = HOLD_Z-.1
    p = ship.part("door_boarding", (0, y, z))
    g, t0, t1, b = .01, .1, -.14, BELLY-z
    v = [(sx*(hw-g), yy, zz) for yy, top in ((g, t0), (ln-g, t1)) for sx, zz in ((-1, b), (1, b), (1, top), (-1, top))]
    p.add(v, [(3, 2, 6, 7), (0, 4, 5, 1)[::-1], (1, 5, 6, 2)[::-1][::-1], (0, 3, 7, 4)[::-1][::-1], (4, 7, 6, 5), (0, 1, 2, 3)], H.YELLOW)
    fix(p)
    p.f = [(i, "tile" if k == 1 else "deck" if k == 0 else m, s, u) for k, (i, m, s, u) in enumerate(p.f)]
    if detail() < 2:
        sl = math.degrees(math.atan2(t1-t0, ln))
        for k in range(1, 20):
            yy = ln*k/20
            p.join(P.box(2*hw-.5, .06, .05, H.YELLOW, 0, (0, yy, t0+(t1-t0)*yy/ln+.02)))
        for sx in (-1, 1):                                       # kerbs, and warning bars down both edges
            p.join(P.box(.08, ln-.3, .12, H.YELLOW, .012).turned("x", sl).at(sx*(hw-.08), ln/2, (t0+t1)/2+.05))
            p.join(P.rod((sx*.9-.22, 0, .02), (sx*.9+.22, 0, .02), .09, H.CAST, 14)).join(P.rod((sx*.9-.28, 0, .02), (sx*.9+.28, 0, .02), .045, STEEL, 12))
    ship.moves(p, "door_boarding", turn=-turn, axis="x")
    ship.door("door_boarding", (0, y, HOLD_Z), (2*hw, 2.6), ("hold", "outside"), True, seconds=6)
    ship.solid((0, y+ln/2, HOLD_Z-.15), (2*hw, ln, .3), kind="floor", door="door_boarding")
    m = rot("x", -turn)[:3, :3]
    a, e = m @ (0, 0, t0), m @ (0, ln, t1)
    d = e-a
    c = (a+e)/2+(0, y, z)
    tilt = math.degrees(math.atan2(d[2], d[1]))
    n = rot("x", tilt)[:3, :3] @ (0, 0, 1)
    ship.solid(c-n*.1, (2*hw, np.linalg.norm(d), .2), rot("x", tilt), "ramp", "door_boarding", "open")
    post = (2.05, y+ln-.9)                                        # works the ramp from the ground
    ship.outside.join(P.box(.14, .12, 2.9, H.YELLOW, .012, (*post, BELLY-1.45))).join(P.box(.36, .34, .03, H.CAST, .005, (*post, BELLY-.012)))
    H.door_button(ship, "door_boarding", (post[0], post[1]+.066, GROUND+1.5), (0, 1, 0), bracket=0)
    ship.entry("boarding", (0, y+e[1]+1.2, GROUND), "door_boarding")


def fix(m):
    """Make a small closed lump face outwards."""
    v = np.asarray(m.v)
    c = v.mean(0)
    f = []
    for i, mat, s, u in m.f:
        q = v[list(i)]
        f.append((i if np.dot(np.cross(q[1]-q[0], q[2]-q[0]), q.mean(0)-c) > 0 else i[::-1], mat, s, u))
    m.f = f


def tank(r, ln, mat, bands=5):
    """Round-ended tank along Y, centred."""
    d = r*.55
    k = 6 if fine() else 3
    pr = [(r*math.sin(a), -ln/2+d-d*math.cos(a)) for a in np.linspace(0, math.pi/2, k)]
    pr += [(x, -z) for x, z in pr[::-1]]
    n = 28 if fine() else 20
    m = P.lathe(pr, mat, n)
    if detail() < 2:
        for i in range(bands):
            z = -ln/2+d+(ln-2*d)*(i+.5)/bands
            m.join(P.lathe([(r, z-.22), (r+.09, z-.2), (r+.09, z+.2), (r, z+.22)], H.YELLOW if mat != H.YELLOW else DARK, n))
    return m.turned("x", -90)


def stern(ship, reg):
    o = ship.outside
    o.join(STERN.body("paint", reg.uv, step=4))
    o.join(STERN.ends(H.GREYWALL))
    end_plate(o, STERN, STERN.s1, False)
    for s in RIBS_STERN:
        for a, b, d in ((STERN.face(H.SIDE), STERN.face(H.ROOF, .02), .3), (STERN.face(H.ROOF, .02), STERN.face(H.ROOF, .02, True), .14), (STERN.face(H.ROOF, .02, True), STERN.face(H.SIDE, 0, True), .3)):
            o.join(H.hoop(STERN, s, a, b, .5, d, bolt=1.6))      # low over the roof, under the heat panels
    for sd in (1, -1):
        for z, m in ((-3.0, pal("#6A4632", .7, .2)), (2.2, H.YELLOW), (-8.3+.0, None)):
            if m is None:
                continue
            o.join(tank(2.35, 21.5, m).at(sd*15.7, -75.75, z))            # ends ahead of the upper thrusters
            if detail() < 2:
                for y in (-84, -76, -68):
                    o.join(P.box(1.2, .5, .7, DARK, .03, (sd*13.3, y, z)))
                o.join(P.tube([(sd*15.7, -86, z), (sd*15.7, -87.4, z), (sd*12, -87.8, z)], .35, STEEL, 10, 1))
        for y in (-84, -68):                                     # cradle down to the runner
            o.join(P.box(.5, .5, 1.2, H.YELLOW, 0, (sd*15.7, y, -5.5)))
    # rockets on a thrust frame
    i = 0
    for z in (-9.2, 0):
        for x in (-8.3, 0, 8.3):
            i += 1
            H.main_engine(ship, i, x, -102.5, z, 3.7, 7.2, wall=-92.0)
            if detail() < 2:
                o.join(P.cyl(2.0, 1.4, "darkmetal", 20, r2=2.7).turned("x", 90).at(x, -91.6, z))
                for a in (45, 135, 225, 315):
                    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                    o.join(P.rod((x+3*c, -92, z+3*s), (x+1.7*c, -95.6, z+1.7*s), .16, H.YELLOW, 8))
    for z in (-4.6, 4.4, -14):
        o.join(P.box(22, .7, .6, H.YELLOW, .04, (0, -92.2, z if z > -10 else -13.8)))
    # heat panels: folded flat on the roof, standing up when open, each hinged along its outer edge
    for sd in (1, -1):
        for k, y in enumerate((-80.5, -69.5)):
            p = ship.part(f"panel_{'right' if sd > 0 else 'left'}_{k+1}", (sd*9.5, y, 6.86))
            p.join(P.box(8.8, 10, .22, H.YPLATE, .03, (-sd*4.4, 0, 0)))
            if detail() < 2:                                     # from far off it would show through the plate
                p.join(P.box(8.5, 9.7, .06, pal("#6B2A1E", .75, .2), 0, (-sd*4.4, 0, -.13)))
            if detail() < 2:
                p.join(H.stripes(9.8, 1.1, 1.1, H.INK).turned("z", 90).at(-sd*8.2, 0, .115))
            if detail() < 2:
                for j in range(4):
                    for i2 in range(3):
                        p.join(P.box(.3, 2.8, .16, H.YELLOW, .05, (-sd*(1.2+1.8*j), -3.2+3.2*i2, .17)))
            # hinge: barrels in turn on the panel and on posts from the roof
            for e in range(5):
                q = p if e % 2 == 0 else o
                at = np.array((0, 0, 0) if q is p else p.pivot)
                q.join(P.rod(at+(0, 1.88*e-4.68, 0), at+(0, 1.88*e-2.84, 0), .18, "darkmetal", 10 if fine() else 8))
                if q is o:
                    o.join(P.box(.34, .9, .36, H.YELLOW, 0, (sd*9.5, y+1.88*e-3.76, 6.68)))
            ship.moves(p, "panels", turn=sd*78, axis="y", start=.12*k, end=.8+.2*k)
            o.join(P.box(.5, 9.4, .16, DARK, 0, (sd*9.5, y, 6.55)))
    H.small_thrusters(ship, STERN, [(S(y), STERN.face(H.SIDE, t, p)) for y, t in ((-88.5, .4), (-90, .95)) for p in (False, True)],
                      .3, .85)


def crane(ship):
    """Gantry that rides the rails over the containers. Parks against the bow block."""
    p = ship.part("crane_gantry", (0, 60.8, 6.55))
    for sd in (1, -1):
        for y in (-1, 1):
            p.join(H.beam((sd*12.72, y, .25), (sd*11.4, y*.6, 5.4), .36, .44, H.YELLOW, 0))
        p.join(P.box(.6, 3.0, .5, DARK, .04, (sd*12.72, 0, .27)))
        if fine():
            p.join(P.box(.28, 1.5, .22, H.YELLOW, .02, (sd*12.1, 0, 2.6)))
    p.join(H.truss((-12.2, 0, 5.9), (12.2, 0, 5.9), 1.3, H.YELLOW, .2, 14))
    p.join(P.box(2.2, 2.2, .8, H.GREYWALL, .05, (4, 0, 6.9)))
    p.join(P.cyl(.5, 1.6, "darkmetal", 14).turned("y", 90).at(3.2, 0, 7.5))
    t = ship.part("crane_hook", (4, 60.8, 6.55+5.2), parent="crane_gantry")
    t.join(P.box(1.8, 1.8, .3, DARK, .04, (0, 0, -.2)))
    if detail() < 2:
        for x in (-.6, .6):
            t.join(P.rod((x, 0, -.3), (x, 0, -1.1), .04, STEEL, 6))
    t.join(P.box(2.6, .5, .25, H.YELLOW, .03, (0, 0, -1.2)))
    ship.moves(p, "crane", slide=-118, axis="y")
    ship.moves(t, "crane", slide=-9, axis="x")


def shapes(ship):
    pts = lambda hull, ss: [hull.point(s, q) for s in ss for q in hull.corners()[:-1]]
    ship.shape("bow", pts(BOW, BOW.ss))
    ship.shape("stern", pts(STERN, STERN.ss))
    ship.shape("tray", pts(TRAY, TRAY.ss))
    box = lambda x0, x1, y0, y1, z0, z1: [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    ship.shape("cargo", box(-13, 13, -63, 64, -12, 9.5))
    ship.shape("tower", box(-7.8, 7.8, 67.5, 93.4, 4.8, 11))
    ship.shape("rockets", box(-12, 12, -102.5, -91, -13, 3.8))
    for sd in (1, -1):
        ship.shape("runner_"+("right" if sd > 0 else "left"), box(sd*13, sd*27, -80, 80, -9, -6)+box(sd*13, sd*25, -75, 75, -12.6, -12.6))


def plain(ship):
    """Small dark fittings, straps and seals in the palette's own colours, so that each room draws fewer surfaces."""
    to = {"darkmetal": DARK, "canvas": pal("#8C8064", .95), "rubber": H.BLACK}
    timber = [(-6, 6, 7.5), (.6, WALL_X, DECKS[2]), (1, WALL_X, DECKS[4]), (.6, WALL_X, DECKS[3])]      # rooms with wooden tables
    for p in ship.parts:
        if p.where == "inside":
            f = []
            for i, m, s, u in p.f:
                if m == "wood":
                    x, y, z = np.add(np.mean([p.v[k] for k in i], 0), p.pivot)
                    if not any(a < x < b and y > 75.2 and c-.1 < z < c+3 for a, b, c in timber):
                        m = pal("#7A5A38", .8)
                f.append((i, to.get(m, m), s, u))
            p.f = f


def build():
    ship = Ship("slow_lorry", "Harrow", LENGTH, GROUND, flies=("vtol",))
    H.set_round(.42)
    H.set_light(True)
    ship.atlas, r_bow, r_stern, boxes, front, strips = paint()
    bays(ship)
    containers(ship, boxes)
    runners(ship, strips)
    bow(ship, r_bow, front)
    stern(ship, r_stern)
    markings(ship)
    ramp(ship)
    crane(ship)
    shapes(ship)
    for n, x, y, z, c in (("right", 27.2, 0, -7, "#54F08A"), ("left", -27.2, 0, -7, "#FF3A26"), ("tail", 0, -92, 7, "#FFFFFF")):
        ship.lamp("light_nav_"+n, (x, y, z), c, 3, 30, "nav")
        ship.outside.join(P.box(.30, .6, .3, {"right": "lightgreen", "left": "lightred"}.get(n, "light"), 0, (x-math.copysign(.1, x)*(x != 0), y, z)))
    ship.outside.join(H.beam((0, -91.3, 5.3), (0, -91.95, 6.9), .16, .16, H.YELLOW))
    for x in (-6, 6):
        ship.lamp(f"light_land_{'l' if x < 0 else 'r'}", (x, 102.8, -9.4), "#FFF4E0", 20, 160, "landing", (0, 1, -.5))
    ship.mark("centre", (0, 0, 0))
    inside.build(ship)
    plain(ship)
    if detail() == 2:                                            # far away, one surface for each moving part
        for p in ship.parts:
            if p.where == "outside" and p.f and p.name != "hull" and not p.name.startswith("cargo"):
                names = [m for _, m, _, _ in p.f if m != "paint"]
                p.f = [(i, max(set(names), key=names.count), s, None) for i, _, s, _ in p.f]
    for k, (at, side) in enumerate((((2.4, 84), "up"), ((0, 0), "down"), ((0, -79), "up"))):
        guns.turret(ship, f"turret_{k+1}", at, "Bolt Driver", 6, "Harrow", side, scale=1.5)
    for k, (side, *at) in enumerate((("right", 34.4, -9), ("left", -34.4, -9))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Harrow", side, scale=1.3, uneven=True)
    if detail() == 1:
        slim(ship.outside, 52600)                                # flat places lose edges nobody sees
    return ship
