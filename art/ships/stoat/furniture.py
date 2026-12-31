"""Ostrell cabins: lockers, desks, bunks, galley and washroom. Fronts face -Y and stand on z = 0 unless said."""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.fittings import flange, pad
from shipkit.mats import STEEL, pal
from shipkit.print import printed
from .looks import *
from .looks import front

STORES = ("SUITS", "SPARES", "RATIONS", "FILTERS", "FIRST AID", "TOOLS", "ROPE", "LAMPS", "WATER", "GLOVES", "CABLE", "SEALS", "MASKS", "BATTERIES", "TAPE", "BLANKETS")
TAGS = dict(zip(("RATIONS", "FILTERS", "FIRST AID", "FUSES", "SEALS", "LAMPS", "BLANKETS", "BOOTS", "TAPE", "CABLE", "WATER", "OIL", "HOSE", "SUITS", "SPARES", "FORMS", "SOAP", "TEA", "VALVES"),
                (1, 2, 3, 4, 5, 6, 7, 8, 15, 10, 11, 12, 13, 14, 21, 16, 17, 18, 19)), SUIT=14, ROPE=22, GLOVES=23, MASKS=2, TOOLS=20)
SHEET, BLANKET = pal("#C9C6BC", .9), pal("#5B6250", .95)


WARE = pal("#AEB3B3", .32, .3)                               # washroom steel, light even in a small dim room


def lockers(w=1.2, h=1.8, d=.45, cols=2, rows=3, mat="sage", names=None):
    m = P.box(w, d, h-.06, DGREY, .01, (0, 0, h/2+.03)).join(P.box(w-.04, d-.08, .07, BLACK, 0, (0, .01, .035)))
    names = names or STORES[(int(w*10)+3*rows+5*cols) % len(STORES):]+STORES
    cw, ch = (w-.02)/cols, (h-.08)/rows
    for i in range(cols):
        for j in range(rows):
            x, z = -w/2+.01+cw*(i+.5), .07+ch*(j+.5)
            f = P.box(cw-.014, ch-.014, .022, mat, .006, (0, 0, .011))
            if fine():
                s = 1 if i % 2 else -1                          # hinges on the outer side, latch opposite
                f.join(P.box(cw-.09, ch-.09, .008, mat, .003, (0, 0, .023)))
                for y in (-.32, .32):
                    f.join(P.cyl(.009, .06, STEEL, 12).turned("x", 90).at(s*(cw/2-.007), y*ch+.03, .024))
                q = -s*(cw/2-.075)
                f.join(P.box(.05, .13, .006, BLACK, .002, (q, 0, .029))).join(P.tube([(q, .045, .030), (q, .045, .052), (q, -.045, .052), (q, -.045, .030)], .007, STEEL, 8, .015))
                f.join(P.cyl(.009, .006, STEEL, 14).at(q, -.054, .031))
                word = names[(i*rows+j) % len(names)]
                high = min(.034, ch*.10, (cw-.20)/len(word)*1.3)
                f.join(words(word, high).at(s*.03, ch*.24, .027))
                if word in TAGS and ch > .25 and cw > .30:      # the stores' own label, taped on
                    f.join(printed("ostrell", f"tag_{TAGS[word]:02d}", hold="flat" if lean() else "tape").turned("x", -90).at(s*.03, ch*.24-high-.062, .0275))
                if ch > .4:
                    for k in range(3):
                        f.join(P.box(cw*.4, .008, .0065, BLACK, 0, (s*.03, -ch*.30-k*.022, .0300)))
            m.join(front(f, x, -d/2, z))
    return m


def console(w=1.0, d=.5, h=.78):
    """Desk with a sloped switch panel. The person sits on the -Y side."""
    m = P.box(w, d, .05, RIB, .012, (0, 0, h-.025)).join(P.box(w-.02, .012, .10, DGREY, .003, (0, -d/2+.03, h-.10)))
    for e in (-1, 1):                                          # side frames, feet bolted down
        x = e*(w/2-.04)
        m.join(P.box(.04, d*.75, h-.07, DGREY, .006, (x, d*.06, (h-.05)/2))).join(P.box(.10, d*.85, .015, STEEL, .003, (x, d*.06, .0075)))
        m.join(bolts([(x+e*.036, y, .015) for y in (-d*.25, d*.36)], .008, .006)) if fine() else None
    m.join(P.box(w-.10, .03, h*.62, DGREY, .004, (0, d*.36, h*.55)))
    if fine():
        m.join(front(louvre(w*.34, .12, 4), -w*.22, d*.36-.015, h*.52)).join(front(bolted(w*.34, .20, RIB, .008, .2), w*.22, d*.36-.015, h*.52))
        for x in (-.05, .02, .07):                             # wiring drops into the floor
            m.join(P.tube([(x, d*.36-.03, h-.05), (x, d*.36-.03, .30), (x*.6, d*.36-.05, .012)], .009, BLACK if x < .05 else ORANGE, 8, .05))
        m.join(P.cyl(.05, .014, STEEL, 20).at(0, d*.36-.05, 0))
    wedge = [(-.15, 0), (.15, 0), (.15, .165), (-.15, .006)]
    m.join(P.slab(wedge, -w*.45, w*.45, DGREY).moved(np.array([[0, 0, 1, 0], [1, 0, 0, d*.12], [0, 1, 0, h], [0, 0, 0, 1.0]])))
    return m.join(switches(w*.88, .31).turned("x", 28).at(0, d*.12, h+.088))


def bunks(n=2, w=.8, ln=1.95, gap=.95, base=.35):
    """Stack of bunks along Y, open side towards -X. Mattress, tucked blanket, rail and a ladder at the foot."""
    m = Mesh()
    top = base+(n-1)*gap+.42
    for k in range(n):
        z = base+k*gap
        m.join(P.box(w-.02, ln-.02, .03, RIB, .004, (0, 0, z-.02)))
        for e in (-1, 1):
            m.join(P.box(.03, ln, .12, RIB, .006, (e*(w/2-.015), 0, z+.02))).join(P.box(w, .03, .12, RIB, .006, (0, e*(ln/2-.015), z+.02)))
        zt = z+.135
        m.join(pad(w-.08, ln-.08, .14, SHEET, .035).at(0, 0, z+.066))
        m.join(pad(w-.24, .36, .10, pal("#D9D4C6", .9), .045, .03, k=3).at(0, ln/2-.27, zt+.05))
        # the blanket lies over the mattress and down both its sides
        a, b, half = -ln/2+.05, ln/2-.62, w/2-.040
        rng, ys = np.random.default_rng(k+3), np.linspace(-ln/2+.05, ln/2-.62, 12 if fine() else 2)
        prof = [(-half-.008, z+.075), (-half-.009, zt-.03), (-half+.022, zt+.010), (0, zt+.016), (half-.022, zt+.010), (half+.009, zt-.03), (half+.008, z+.075)]
        if fine():
            prof = prof[:3]+[(x, zt+.012) for x in np.linspace(-half+.09, half-.09, 5)]+prof[4:]
        c = len(prof)
        v = [(x, y, q+(.006*math.sin(9*y+4*x+k)+.004*rng.random() if 2 < i < c-3 else 0)) for y in ys for i, (x, q) in enumerate(prof)]
        m.add(v, [((i+1)*c+j, i*c+j, i*c+j+1, (i+1)*c+j+1) for i in range(len(ys)-1) for j in range(c-1)], BLANKET, smooth=True)
        if fine():                                             # turned-back top edge
            m.join(pad(w-.075, .13, .026, SHEET, .012).at(0, b+.02, zt+.022))
            m.join(P.tube([(-w/2+.015, -ln*.05, z+.08), (-w/2+.015, -ln*.05, z+.30), (-w/2+.015, ln*.36, z+.30), (-w/2+.015, ln*.36, z+.08)], .014, YELLOW, 10, .07))
            m.join(P.box(.12, .05, .05, BLACK, .008, (w/2-.09, ln/2-.045, z+.40))).join(P.box(.08, .012, .03, "lightwarm", .003, (w/2-.09, ln/2-.075, z+.40)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.045, .045, top, DGREY, .006, (a*(w/2-.022), b*(ln/2-.022), top/2))).join(P.box(.09, .09, .012, STEEL, .002, (a*(w/2-.022), b*(ln/2-.022), .006)))
    for b in (-1, 1):
        m.join(P.box(w-.09, .03, .03, DGREY, .005, (0, b*(ln/2-.022), top-.02)))
    m.join(P.box(.03, ln-.09, .03, DGREY, .005, (w/2-.022, 0, top-.02)))
    if n > 1 and detail() < 2:
        x, y = -w/2-.035, -ln/2+.24
        t = base+(n-1)*gap+.38
        for e in (-.17, .17):
            m.join(P.tube([(x, y+e, .01), (x, y+e, t), (-w/2+.02, y+e, t)], .014, YELLOW, 10, .05))
            m.join(P.box(.035, .03, .03, STEEL, .003, (x+.018, y+e, base+.02)))
        for q in np.arange(.28, t-.05, .27):
            m.join(P.rod((x, y-.17, q), (x, y+.17, q), .012, YELLOW, 10))
    return m


def rifle():
    """Ostrell pattern: slotted handguard, flat top rail, open triangular stock, ribbed magazine. Muzzle up, sights towards +Y, butt on z = 0."""
    m = P.box(.040, .11, .018, BLACK, .005, (0, -.045, .009))
    m.join(P.rod((0, -.005, .01), (0, -.012, .28), .009, DGREY, 10)).join(P.rod((0, -.095, .01), (0, -.045, .28), .009, DGREY, 10))
    m.join(P.box(.046, .085, .23, DGREY, .008, (0, -.025, .385))).join(P.box(.044, .062, .30, DGREY, .008, (0, -.020, .650)))
    m.join(P.box(.020, .014, .50, BLACK, .002, (0, .022, .55)))
    m.join(P.cyl(.0105, .20, STEEL, 14).at(0, -.022, .80)).join(P.cyl(.017, .07, BLACK, 14, bevel=.003).at(0, -.022, .985))
    m.join(P.box(.034, .13, .055, BLACK, .006).turned("x", 12).at(0, -.115, .425))                 # magazine
    m.join(P.box(.032, .085, .036, BLACK, .008).turned("x", -25).at(0, -.10, .285))                # grip
    if fine():
        for k in range(4):
            m.join(P.box(.0375, .006, .050, DGREY, .001).turned("x", 12).at(0, -.085-.022*k, .431-.0046*k))
        for z in np.arange(.55, .78, .055):
            for s in (-1, 1):
                m.join(P.box(.004, .030, .034, BLACK, .001, (s*.0215, -.020, z)))
        for z in np.arange(.33, .79, .022 if not lean() else .066):
            m.join(P.box(.021, .006, .010, DGREY, 0, (0, .031, z)))
        m.join(P.tube([(0, -.062, .305), (0, -.095, .32), (0, -.095, .36), (0, -.066, .37)], .004, BLACK, 8, .012))
        m.join(P.box(.004, .012, .05, STEEL, 0, (.0245, -.02, .43))).join(P.box(.024, .02, .03, BLACK, .003, (0, .036, .76)))
    return m


def gunrack(w=1.2, n=6):
    """Rack against a wall at +Y, 1.45 m high: butts in a trough, barrels in a barred rest with a lock."""
    m = P.box(w, .02, 1.36, "darkmetal", .004, (0, .09, .76))
    m.join(P.box(w, .26, .20, "sage", .010, (0, -.02, .10)))
    m.join(P.box(w, .03, .05, DGREY, .004, (0, -.125, .225)))
    z0 = .22
    for x in (-w/2+.012, w/2-.012):
        m.join(P.box(.024, .22, 1.24, DGREY, .005, (x, -.01, .82)))
    m.join(P.box(w-.05, .10, .03, RIB, .005, (0, .04, z0+.78))).join(P.box(w-.05, .20, .024, DGREY, .005, (0, -.01, 1.43)))
    for i in range(n):
        x = -w/2+.05+(w-.10)*(i+.5)/n
        m.join(rifle().at(x, .012, z0))
        if fine():
            for s in (-1, 1):
                m.join(P.box(.012, .05, .04, BLACK, .003, (x+s*.032, -.018, z0+.80)))
    if fine():
        m.join(P.rod((-w/2+.02, -.055, z0+.80), (w/2-.02, -.055, z0+.80), .009, YELLOW, 12)).join(P.box(.05, .03, .06, BRONZE, .006, (w/2-.055, -.065, z0+.77)))
        m.join(torus(.016, .004, STEEL, 16, 6).turned("y", 90).at(w/2-.055, -.06, z0+.805))
        m.join(front(words("ARMS", .035), 0, -.151, .10))
    return m


def table(w=1.6, d=.75, h=.76):
    m = P.slab(P.rounded(w, d, .07), h-.022, h, RIB, BLACK).join(P.box(w*.72, d*.5, .03, DGREY, .005, (0, 0, h-.037)))
    for x in ((-w*.28, w*.28) if w > 1.0 else (0,)):
        m.join(P.box(.09, .16, h-.06, DGREY, .010, (x, 0, h/2-.02))).join(P.box(.20, d*.72, .02, DGREY, .005, (x, 0, .010)))
        m.join(bolts([(x+a*.07, b*d*.30, .02) for a in (-1, 1) for b in (-1, 1)], .010, .008))
    return m


def bench(w=1.6, d=.38, h=.46):
    m = pad(w, d, .07, SEAT, .028, .008, mid=5).at(0, 0, h-.035).join(P.box(w-.04, d-.05, .02, DGREY, .004, (0, 0, h-.078)))
    n = max(2, round(w/1.1))
    for x in np.linspace(-w/2+.18, w/2-.18, n):
        m.join(P.box(.05, .12, h-.09, DGREY, .006, (x, 0, (h-.09)/2))).join(P.box(.12, d*.8, .015, DGREY, .004, (x, 0, .0075)))
        m.join(bolts([(x, b*d*.33, .015) for b in (-1, 1)], .009, .007))
    return m


def mug(color=None):
    c = pal(color or "#C9C4B4", .45)
    m = P.lathe([(0, 0), (.033, 0), (.038, .005), (.040, .088), (.0385, .092), (.036, .088), (.034, .010), (0, .009)], c, 28)
    m.join(P.lathe([(.0345, .072), (0, .072)], pal("#3B2416", .2), 24))
    return m.join(P.tube([(.037, 0, .076), (.066, 0, .073), (.066, 0, .028), (.037, 0, .022)], .0055, c, 10, .02))


def kettle():
    m = P.lathe([(0, 0), (.088, 0), (.096, .010), (.098, .04), (.086, .12), (.055, .155), (.050, .158), (.046, .166), (.012, .172), (.012, .180), (.016, .188), (.010, .196), (0, .197)], "bare", 36)
    m.join(P.tube([(.080, 0, .07), (.125, 0, .105), (.150, 0, .150)], .013, "bare", 14, .03))
    return m.join(P.tube([(-.070, 0, .135), (-.085, 0, .235), (.060, 0, .235), (.062, 0, .150)], .008, BLACK, 10, .05))


def bowl(w, d, deep, rim=.02, mat="bare"):
    """Sink let into a top at z = 0: rim, sloping sides, a floor with its drain."""
    a, b, c = P.rounded(w+2*rim, d+2*rim, .05), P.rounded(w, d, .045), P.rounded(w*.86, d*.84, .04)
    m = P.ring(a, b, -.004, .005, mat)
    n = len(b)
    v = [(x, y, .003) for x, y in b]+[(x, y, -deep) for x, y in c]
    m.add(v, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], mat, smooth=True).add([(x, y, -deep) for x, y in c], [tuple(range(n))], mat)
    return m.join(P.lathe([(.032, 0), (.032, .003), (.022, .003), (.018, -.002), (0, -.002)], STEEL, 20).at(0, 0, -deep+.001))


def tap(h=.28, reach=.18, mat=STEEL):
    """Mixer tap on z = 0, spout towards -Y, with two levers."""
    m = P.box(.16, .05, .016, mat, .005, (0, 0, .008)).join(P.tube([(0, 0, .012), (0, 0, h), (0, -reach, h), (0, -reach, h-.06)], .011, mat, 14, .06))
    m.join(P.cyl(.018, .03, mat, 18, bevel=.003).at(0, 0, .014))
    for s, c in ((-1, RED), (1, pal("#3B5A78", .4))):
        m.join(P.cyl(.014, .035, mat, 16, bevel=.003).at(s*.058, 0, .014)).join(P.box(.014, .05, .008, c, .003, (s*.058, -.018, .052)))
    return m


def counter(w=2.0, d=.6, h=.92):
    """Galley: cupboards, a two-ring hob with rails, a sink that holds water, and a splash back at +Y."""
    n = max(2, round(w/.6))
    m = lockers(w, h-.05, d, n, 1, names=("PANS", "RATIONS", "WASTE", "PLATES", "WATER", "TINS", "CUPS", "FLOUR"))
    sx, sy, sw, sd = w*.24, -.02, min(.44, w*.26), d*.56
    z0 = h-.05
    if not fine():
        return m.join(P.box(w+.02, d+.04, .05, "bare", .01, (0, 0, h-.025)))
    X0, X1, Y0, Y1 = -w/2-.01, w/2+.01, -d/2-.02, d/2+.02
    for x0, x1, y0, y1 in ((X0, sx-sw/2, Y0, Y1), (sx+sw/2, X1, Y0, Y1), (sx-sw/2, sx+sw/2, Y0, sy-sd/2), (sx-sw/2, sx+sw/2, sy+sd/2, Y1)):
        m.add([(x, y, z) for z in (z0, h) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [(4, 5, 6, 7), (3, 2, 1, 0)], "bare")
    m.add([(x, y, z) for z in (z0, h) for x, y in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1))], [(k, (k+1) % 4, 4+(k+1) % 4, 4+k) for k in range(4)], "bare")
    m.join(bowl(sw-.05, sd-.05, .045, .026).at(sx, sy, h))
    m.join(tap(.26, .15).at(sx, sy+sd/2+.045, h))
    x = -w*.27
    m.join(P.box(.56, .34, .014, BLACK, .004, (x, -.03, h+.007)))
    for e in (-1, 1):
        m.join(P.lathe([(.095, 0), (.095, .008), (.082, .010), (.080, .004), (.060, .004), (.058, .010), (.040, .010), (.038, .004), (0, .004)], "darkmetal", 36).at(x+e*.135, -.03, h+.013))
        m.join(front(knob(.018, 40*e), x+e*.07, -d/2-.02, h-.025))
    for e in (-1, 1):                                          # rails keep the pans on the hob
        m.join(P.tube([(x+e*.265, -.17, h+.012), (x+e*.265, -.17, h+.05), (x+e*.265, .11, h+.05), (x+e*.265, .11, h+.012)], .006, STEEL, 10, .02))
    m.join(P.tube([(x-.25, .125, h+.012), (x-.25, .125, h+.05), (x+.25, .125, h+.05), (x+.25, .125, h+.012)], .006, STEEL, 10, .02))
    m.join(kettle().turned("z", 215).at(x-.135, -.03, h+.024))
    m.join(P.box(w, .012, .10, "bare", .003, (0, d/2+.012, h+.05)))
    for i, c in enumerate(("#6F7F5C", "#C9C4B4", "#9A2F22")):
        m.join(mug(c).turned("z", 30+80*i).at(.02+i*.10-.05, d*.28, h))
    return m


def washroom():
    """Steel toilet and basin against a wall at +Y, 1.1 m wide."""
    m = Mesh()
    x = -.28
    m.join(P.lathe([(.13, 0), (.13, .03), (.11, .06), (.12, .20), (.185, .34), (.195, .385), (.19, .395), (.16, .395), (.15, .36), (.09, .24), (0, .21)], WARE, 40).at(x, -.13, 0))
    m.join(P.box(.20, .22, .30, WARE, .02, (x, .05, .22)))
    seat = P.lathe([(.145, .0), (.200, .0), (.208, .012), (.200, .024), (.150, .024), (.143, .012), (.145, 0)], BLACK, 40)
    m.join(seat.at(x, -.13, .397))
    m.join(P.cyl(.200, .018, BLACK, 40, bevel=.006).turned("x", 82).at(x, .115, .60)).join(P.box(.16, .04, .05, STEEL, .006, (x, .085, .412)))
    m.join(P.box(.42, .10, .92, RIB, .012, (x, .18, .46)))
    if fine():
        m.join(front(P.box(.07, .05, .006, STEEL, .002, (0, 0, .003)).join(P.box(.05, .032, .008, TAG, .003, (0, 0, .008))), x, .13, .84))
        m.join(front(bolted(.34, .10, DGREY, .006, .2), x, .13, .74))
    b = .30
    m.join(P.box(.05, .24, .74, RIB, .008, (b, .10, .40)))
    for c0, c1, r0, r1 in ((b-.23, b-.155, -.16, .20), (b+.155, b+.23, -.16, .20), (b-.155, b+.155, -.16, -.115), (b-.155, b+.155, .085, .20)):
        m.join(P.box(c1-c0, r1-r0, .10, WARE, 0, ((c0+c1)/2, (r0+r1)/2, .85)))
    m.join(bowl(.31, .20, .085, .018).at(b, -.015, .90)).join(P.box(.33, .22, .02, WARE, .004, (b, -.015, .806)))
    m.join(tap(.16, .12).at(b, .13, .90))
    m.join(P.tube([(b+.06, .0, .80), (b+.06, .0, .66), (b+.06, .16, .66), (b+.06, .16, .02)], .016, STEEL, 14, .05))
    if fine():
        m.join(P.box(.09, .06, .02, TAG, .008, (b-.17, .14, .91)))
        m.join(P.rod((b+.25, -.14, .74), (b+.25, .10, .74), .008, STEEL, 12)).join(P.rod((b+.23, -.14, .80), (b+.25, -.14, .74), .008, STEEL, 10)).join(P.rod((b+.23, .10, .80), (b+.25, .10, .74), .008, STEEL, 10))
        v = [(b+.25+s*.012+.004*math.sin(9*q), y, z) for s in (-1, 1) for z in (.75, .42) for q, y in enumerate(np.linspace(-.11, .07, 7))]
        k = 7
        m.add(v, [(i, i+1, k+i+1, k+i) for i in range(6)]+[(2*k+i, 3*k+i, 3*k+i+1, 2*k+i+1) for i in range(6)]+[(i+1, i, 2*k+i, 2*k+i+1) for i in range(6)], SAGE, smooth=True)
    return m


def mirror(w=.40, h=.52):
    """Bright steel mirror in a frame with a lamp bar over it. Faces +Z."""
    m = P.box(w+.04, h+.04, .018, DGREY, .006, (0, 0, .009)).join(P.box(w, h, .002, pal("#AEB9BE", .10, .25), 0, (0, 0, .020)))
    m.join(P.box(w*.8, .035, .05, BLACK, .008, (0, h/2+.05, .025))).join(P.box(w*.74, .024, .006, "light", .002, (0, h/2+.05, .052)))
    return m.join(bolts([(x*(w/2+.010), y*(h/2+.010), .018) for x in (-1, 1) for y in (-1, 1)], .006, .004, washer=False))


def medbed():
    """Sick bay bed along Y with a hood of instruments at the head (+Y)."""
    m = pad(.76, 1.94, .14, TAG, .05, mid=5).at(0, 0, .71).join(P.box(.82, 2.0, .06, RIB, .015, (0, 0, .61)))
    m.join(P.box(.42, 1.2, .50, DGREY, .02, (0, 0, .33))).join(P.box(.60, 1.5, .03, DGREY, .006, (0, 0, .065))).join(P.box(.5, 1.3, .05, BLACK, 0, (0, 0, .025)))
    m.join(pad(.52, .34, .10, pal("#EDEAE0", .9), .045, .03, k=3).at(0, .74, .825))
    for s in (-1, 1):
        m.join(P.tube([(s*.43, -.45, .60), (s*.43, -.45, .92), (s*.43, .40, .92), (s*.43, .40, .60)], .014, STEEL, 12, .08)).join(P.rod((s*.43, -.45, .76), (s*.43, .40, .76), .010, STEEL, 10))
        m.join(P.box(.05, .10, .06, RIB, .006, (s*.41, -.45, .61))).join(P.box(.05, .10, .06, RIB, .006, (s*.41, .40, .61)))
    m.join(P.box(.30, .10, 1.10, DGREY, .02, (0, 1.05, .55))).join(P.box(.86, .28, .40, GREY, .03, (0, .95, 1.25)))
    if fine():
        for y in (-.35, .10):
            m.join(P.box(.80, .05, .006, WEB, 0, (0, y, .786))).join(P.box(.06, .06, .014, STEEL, .003, (.1, y, .792)))
        m.join(front(P.box(.44, .24, .010, BLACK, .004, (0, 0, .005)).join(P.box(.40, .20, .002, "screen", 0, (0, 0, .011))), -.16, .81, 1.26))
        for z, v in ((1.33, .4), (1.18, .7)):
            m.join(front(gauge(.045, v), .24, .81, z))
        for i in range(3):
            m.join(front(lamp(("lightgreen", "lightgreen", "lightamber")[i]), .34, .81, 1.18+i*.06))
        m.join(P.tube([(.30, .90, 1.05), (.40, .85, .95), (.36, .66, .80)], .007, pal("#B9C8CC", .3), 8, .08))
    return m
