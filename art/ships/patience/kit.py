"""What fills the Patience's rooms: things on walls, lockers, seats, beds, stores and machines.

Made light, because she has eighteen rooms to fill. Fronts face -Y and things stand on z = 0. Wall things hang
with their back on y = 0 and their middle at z = 0 unless the comment says otherwise.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, fittings as F, prims as P, rot
from shipkit.mats import STEEL, pal
from shipkit.print import printed, spine
from stoat import ostrell as O

CAST, COPPER, CREAM = pal("#77766F", .5, .6), pal("#9A5B34", .35, .8), pal("#C9C6BC", .45, .2)
HOSE, FACE, CARD = pal("#141413", .75), pal("#E6E2D4", .7), pal("#7D7053", .8)
BLANKET, SHEET, CLOTH = pal("#5B6250", .95), pal("#D9D4C6", .9), pal("#8FA39A", .95)
WORN = pal("#A9834A", .8)


# ------------------------------------------------------------------ small parts
def box(x, y, z, sx, sy, sz, mat, b=0):
    return P.box(sx, sy, sz, mat, b if b > .012 else 0, (x, y, z))


def few(n, r):
    """Sides for a round thing: the kit picks for big ones, five or six do for rods as thin as a finger."""
    return n if n < 8 else 5 if r <= .012 else 6 if r <= .02 else 8


def rod(a, b, r, mat, n=8):
    return P.rod(a, b, r, mat, few(n, r))


def cyl(r, h, mat, n=8, r2=None):
    return P.cyl(r, h, mat, few(n, max(r, r2 or 0)), r2)


def lathe(profile, mat, n=8, *a, **k):
    return P.lathe(profile, mat, few(n, max(r for r, _ in profile)), *a, **k)


def tube(points, r, mat, n=8, corner=0.0):
    """Pipe through points. Thinner ones get fewer cuts round a corner than the kit's own."""
    if corner and r < .12:
        p = [np.asarray(q, float) for q in points]
        out = [p[0]]
        for i in range(1, len(p)-1):
            a, b = p[i-1]-p[i], p[i+1]-p[i]
            la, lb = np.linalg.norm(a), np.linalg.norm(b)
            c = min(corner, la*.45, lb*.45)
            a, b = p[i]+a/la*c, p[i]+b/lb*c
            out += [(1-t)**2*a+2*t*(1-t)*p[i]+t*t*b for t in ((.12, .88) if r < .02 else (0, .5, 1))]
        points, corner = out+[p[-1]], 0
    return P.tube(points, r, mat, few(n, r), corner)


def soft(w, ln, h, mat, r=.04, crown=.0):
    """Cushion standing on z = 0, flat underneath, since a headrest is seen from behind: round shoulders and corners, two dozen faces where F.pad has a hundred."""
    r = min(r, h*.9, w*.4, ln*.4)
    ring = lambda e, z, c: [(sx*(w/2-e-(c if k == q else 0)), sy*(ln/2-e-(0 if k == q else c)), z) for sx, sy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1)) for k in (0, 1)]
    v = ring(0, 0, r)+ring(0, h-r, r)+ring(r*.8, h-r*.1, r*.5)+[(0, 0, h+crown)]
    f = [(i*8+k, i*8+(k+1) % 8, i*8+8+(k+1) % 8, i*8+8+k) for i in range(2) for k in range(8)]+[(16+k, 16+(k+1) % 8, 24) for k in range(8)]+[tuple(range(8))[::-1]]
    return Mesh().add(v, f, mat, smooth=True)


def quad(x, y, z, w, h, mat, turn=0):
    """Flat piece a hand's breadth or less, facing -Y, tilted about X."""
    m = Mesh().add([(-w/2, 0, -h/2), (w/2, 0, -h/2), (w/2, 0, h/2), (-w/2, 0, h/2)], [(0, 1, 2, 3)], mat)
    return (m.turned("x", turn) if turn else m).at(x, y, z)


def border(w, h, t, mat):
    """Flat frame round a panel, mitred, facing -Y."""
    v = [(x*(w/2+e), 0, z*(h/2+e)) for e in (t/2, -t/2) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return Mesh().add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k) for k in range(4)], mat)


def rung(a, b, r, mat):
    """Bar between two uprights: four sides, no ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b-a)/np.linalg.norm(b-a)
    q = np.array([0, 0, 1.0])
    p = np.cross(d, q)
    v = [tuple(o+r*(p*i+q*j)) for o in (a, b) for i, j in ((-1, 0), (0, -1), (1, 0), (0, 1))]
    return Mesh().add(v, [(4+k, 4+(k+1) % 4, (k+1) % 4, k) for k in range(4)], mat)


def disc(r, h, mat, n=14, r2=None):
    """Round thing standing out from a wall: from y = 0 to y = -h."""
    return cyl(r, h, mat, n, r2).turned("x", 90)


def lie(m):
    """Turn something made up +Z to run along +Y."""
    return m.turned("x", -90)


def screws(points, r=.009, mat=STEEL):
    """Heads on a front face, at (x, y, z)."""
    m = Mesh()
    for x, y, z in points if fine() else ():
        m.join(quad(0, 0, 0, r*1.7, r*1.7, mat).turned("y", 30).at(x, y-.004, z))
    return m


def corners(w, h, y, inset=.03, mid=False):
    p = [(a*(w/2-inset), y, b*(h/2-inset)) for a in (-1, 1) for b in (-1, 1)]
    return p+([(0, y, b*(h/2-inset)) for b in (-1, 1)] if mid else [])


def flange(r, mat=CAST, bolts=6, thick=None, n=16):
    """Bolted ring round a pipe of radius r, on z = 0 and rising."""
    t = thick or max(.02, r*.35)
    m = cyl(r*1.65, t, mat, n)
    if fine():
        for a in np.linspace(0, 2*math.pi, bolts, endpoint=False):
            if r > .10:
                m.join(P.box(r*.26, r*.26, t*.5, STEEL, 0, (r*1.36*math.cos(a), r*1.36*math.sin(a), t*1.2)))
            else:
                m.join(quad(0, 0, 0, r*.3, r*.3, STEEL, -90).at(r*1.36*math.cos(a), r*1.36*math.sin(a), t+.004))
    return m


def pipe(points, r, mat="bare", n=10, corner=None, ends=(1, 1), clamps=()):
    """Pipe with a bolted ring at each end that meets something, and steel bands at points along it (part of the first leg)."""
    p = [np.asarray(q, float) for q in points]
    m = tube(p, r, mat, n, corner if corner is not None else r*2.5)
    for on, a, b in ((ends[0], p[0], p[1]), (ends[1], p[-1], p[-2])):
        if on:
            m.join(flange(r).moved(P.between(a, b)))
    for t in clamps:
        c = p[0]+(p[1]-p[0])*t
        m.join(cyl(r*1.25, max(.02, r*.6), STEEL, 10).moved(P.between(c, p[1])))
    return m


def gauge(r=.06, turn=30, rim=STEEL):
    m = lathe([(r, 0), (r, .035), (r*.84, .035)], rim).join(lathe([(r*.84, .034), (0, .034)], FACE)).turned("x", 90)
    m.join(quad(0, -.0405, r*.22, .008, r*.75, O.RED).turned("y", turn))
    for a in (-90, 0, 90) if fine() else ():
        m.join(quad(0, -.0400, r*.66, .006, r*.18, O.BLACK).turned("y", a))
    return m.join(quad(0, -.0415, 0, r*.24, r*.24, O.BLACK))


def lamps(cols, gap=.05, s=.022):
    m = box(0, -.006, 0, gap*len(cols)+.02, .012, s+.03, O.BLACK)
    for i, c in enumerate(cols):
        m.join(quad((i-(len(cols)-1)/2)*gap, -.017, 0, s, s, c))
    return m


def pull(w=.14, mat=O.BLACK, stand=.035):
    """Bar handle along X."""
    m = box(0, -stand, 0, w+.016, .016, .016, mat)
    for x in (-w/2, w/2):
        v = [(x+a*.007, y, b*.007) for y in (.001, -stand) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        m.add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k) for k in range(4)], mat)
    return m


BEHIND = ("POWER", "WATER", "AIR TRIM", "DATA", "COOLANT", "LIGHTING", "FIRE MAIN", "HEATING")


def hatch(w=.7, h=.5, mat=O.GREY, handle=True, slots=0, label=None):
    """Access panel: seal, plate, quarter-turn screws, handle, louvres if asked. label: what is behind it, a number into BEHIND."""
    m = box(0, -.006, 0, w+.03, .012, h+.03, O.BLACK).join(box(0, -.018, 0, w, .024, h, mat))
    m.join(screws(corners(w, h, -.030, .035, w > .8), .013))
    if handle:
        m.join(pull(.16, O.YELLOW).at(0, -.030, -h*.28 if slots else 0))
    for i in range(slots):
        z, x = h*.34-i*.052, w*.33
        m.add([(-x, -.047, z-.016), (x, -.047, z-.016), (x, -.031, z+.016), (-x, -.031, z+.016)], [(0, 1, 2, 3)], O.DGREY)
        m.add([(-x, -.031, z-.028), (x, -.031, z-.028), (x, -.047, z-.016), (-x, -.047, z-.016)], [(0, 1, 2, 3)], O.BLACK)
    if label is not None:
        from .outfit import words
        for e in (-1, 1):                                        # hinges, the maker's plate, and what you will find
            m.join(quad(-w/2+.014, -.0325, e*h*.30, .022, .09, STEEL))
        m.join(words(f"{BEHIND[label % len(BEHIND)]} {label*7 % 40+1}", min(.055, h*.1), O.BLACK).turned("x", 90).at(0, -.0325, -h*.06 if slots else h*.20))
        m.join(quad(w*.30, -.032, -h*.34, .13, .06, O.TAG)).join(quad(w*.30, -.0325, -h*.325, .10, .006, O.BLACK)).join(quad(w*.30, -.0325, -h*.355, .08, .006, O.BLACK))
    return m


def vent(w=.62, h=.40):
    """Air grille: a frame with tilted blades over a dark hole."""
    m = quad(0, -.004, 0, w-.04, h-.04, O.BLACK)
    for z in (-1, 1):
        m.join(box(0, -.02, z*(h/2-.02), w, .04, .04, O.RIB)).join(box(z*(w/2-.02), -.02, 0, .04, .04, h-.08, O.RIB))
    n = max(3, round((h-.1)/.055))
    for i in range(n):
        m.join(quad(0, -.022, -(h-.1)/2+(h-.1)*(i+.5)/n, w-.08, .036, O.GREY, -38))
    return m.join(screws(corners(w, h, -.04, .02), .010))


def jbox(up=.9, down=0, cols=("lightgreen",), bend=False):
    """Junction box with its conduit going up the wall, on clips, to a ring where it goes through the ceiling, or bent into the wall."""
    m = box(0, -.055, 0, .26, .11, .34, O.DGREY).join(quad(0, -.113, 0, .23, .31, O.GREY)).join(screws(corners(.23, .31, -.114, .022)))
    m.join(lamps(cols, .04, .016).at(0, -.116, .10)).join(box(0, -.124, -.02, .035, .02, .06, O.RED))
    for x, r in ((-.06, .017), (.05, .012)):
        m.join(tube([(x, -.045, .17), (x, -.045, up), (x, .01, up)], r, "bare", 6) if bend else rod((x, -.045, .17), (x, -.045, up), r, "bare", 6)).join(cyl(r*1.6, .035, O.BLACK, 6).at(x, -.045, .165))
    for z in np.arange(.55, up-.1, .9):
        m.join(box(-.005, -.024, z, .17, .048, .025, STEEL))
    if down:
        m.join(rod((0, -.045, -down), (0, -.045, -.17), .012, "bare", 5)).join(box(0, -.03, -down, .11, .06, .13, O.DGREY))
    return m


def switches():
    """Light switches and a call button by a door."""
    m = box(0, -.012, 0, .13, .024, .24, O.RIB, .006).join(screws(corners(.13, .24, -.024, .014), .006))
    for z, t in ((.055, 14), (-.005, -14)):
        m.join(box(0, 0, 0, .05, .016, .036, O.BLACK).turned("x", t).at(0, -.028, z))
    return m.join(disc(.018, .034, "lightamber", 10).at(0, 0, -.07))


def doorbox():
    """Yellow box that works a big door: two buttons, a lamp and a conduit up the wall."""
    m = box(0, -.07, 0, .26, .14, .46, O.YELLOW, .014).join(box(0, -.142, 0, .22, .006, .42, O.BLACK)).join(screws(corners(.26, .46, -.140, .012), .008))
    for z, c in ((.08, "lightgreen"), (-.08, O.RED)):
        m.join(disc(.055, .02, STEEL, 18).at(0, -.145, z)).join(disc(.042, .04, c, 18).at(0, -.145, z))
    m.join(box(0, -.150, .175, .10, .012, .02, "lightamber")).join(tube([(0, -.05, .23), (0, -.05, 1.5), (0, .01, 1.5)], .02, "bare", 8)).join(cyl(.032, .04, O.BLACK, 10).at(0, -.05, .23))
    for z in (.7, 1.3):
        m.join(box(0, -.025, z, .07, .05, .03, STEEL))
    return m


def pedestal():
    """The same on a post, standing on the deck, facing -Y."""
    m = box(0, 0, .012, .34, .34, .024, STEEL).join(box(0, 0, .52, .12, .12, 1.0, O.DGREY, .012))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(cyl(.018, .02, STEEL, 6).at(a*.13, b*.13, .024))
    g = box(0, -.05, 0, .32, .10, .40, O.YELLOW, .014).join(box(0, -.102, 0, .28, .006, .36, O.BLACK))
    for z, c in ((.07, "lightgreen"), (-.08, O.RED)):
        g.join(disc(.05, .018, STEEL, 16).at(0, -.104, z)).join(disc(.038, .035, c, 16).at(0, -.104, z))
    return m.join(box(0, .02, 1.08, .09, .06, .26, O.DGREY)).join(g.turned("x", -25).at(0, .0, 1.16))


def board(w, h):
    """Cork board in a steel frame, for whatever people pin up."""
    m = box(0, -.010, 0, w, .02, h, pal("#7A6A4C", .95))
    for s in (-1, 1):
        m.join(box(s*(w/2+.012), -.016, 0, .025, .032, h+.05, O.RIB)).join(box(0, -.016, s*(h/2+.012), w, .032, .025, O.RIB))
    for i, c in enumerate((O.RED, O.YELLOW, "sage", O.RED, O.YELLOW)):
        m.join(disc(.010, .012, c, 8).at(-w*.42+i*.05, -.02, h*.42))
    return m


def ladder(height, width=.46, mat=O.YELLOW, back=.1, foot=True):
    """Tall ladder on wall brackets, climbed from -Y. Light: one of these is 30 m long."""
    m = Mesh()
    for s in (-1, 1):
        m.join(rod((s*width/2, 0, .006), (s*width/2, 0, height), .02, mat, 8))
        if foot:
            m.join(cyl(.045, .012, STEEL, 12).at(s*width/2, 0, 0))
        for z in np.arange(.45, height-.1, 1.5) if fine() else ():
            m.join(box(s*width/2, back/2, z, .03, back, .03, mat)).join(box(s*width/2, back-.004, z, .06, .008, .10, STEEL))
    for k in range(int(height/.3)):
        m.join(rung((-width/2, 0, .3*(k+.7)), (width/2, 0, .3*(k+.7)), .018, mat))
    return m


def intercom():
    """Wall telephone in its cradle."""
    m = box(0, -.035, 0, .20, .07, .30, O.DGREY).join(quad(.045, -.073, -.02, .075, .17, O.BLACK))
    for i in range(9):
        m.join(quad(.022+i % 3*.023, -.077, .035-i//3*.036, .016, .022, O.TAG))
    m.join(box(-.05, -.096, 0, .035, .03, .21, O.BLACK))
    for z in (-.085, .085):
        m.join(box(-.05, -.082, z, .05, .035, .05, O.BLACK))
    return m.join(P.tube([(-.05, -.09, -.11), (-.06, -.09, -.22), (-.03, -.08, -.29), (.01, -.06, -.27), (.03, -.04, -.15)], .006, HOSE, 4)).join(quad(.045, -.073, .095, .05, .02, "lightgreen"))


def grab(ln=.6, mat=O.ORANGE, stand=.06):
    """Grab rail on two bolted feet, `stand` off the wall."""
    m = tube([(-ln/2, .001, 0), (-ln/2, -stand, 0), (ln/2, -stand, 0), (ln/2, .001, 0)], .016, mat, 8, .03)
    for x in (-ln/2, ln/2):
        m.join(disc(.034, .008, mat, 10).at(x, 0, 0))
    return m


def fire_point(hose=False):
    """Extinguisher hung in a bracket on a red board; its foot is 0.35 below the middle. The board is thick enough to
    stand in front of the orange rail that runs along every wall."""
    m = box(0, -.017, 0, .30, .034, .86, O.RED, .004).join(screws(corners(.30, .86, -.034, .025)))
    from .outfit import words
    m.join(words("FIRE", .075, O.TAG).turned("x", 90).at(0, -.0365, .30))
    return m.join(extinguisher().at(0, -.114, -.33))


def extinguisher():
    """The kit's bottle in its bracket with a quarter of its triangles, back on y = 0.08: she carries two dozen."""
    m, brass = lathe([(.060, 0), (.069, .015), (.0695, .398), (.062, .432), (.040, .455), (.021, .463)], O.RED, 16, True), pal("#A98B4C", .35, .9)
    m.join(cyl(.022, .016, brass, 8).at(0, 0, .462)).join(box(0, 0, .500, .030, .026, .044, brass)).join(disc(.0145, .012, O.BLACK, 10).at(0, -.012, .497)).join(disc(.0115, .013, FACE, 8).at(0, -.012, .497))
    for r, z0, z1, a, mid, c in ((.0706, .10, .235, 112, 0, FACE), (.0711, .207, .235, 112, 0, O.BLACK), (.0716, .213, .229, 70, 0, O.YELLOW), (.0711, .13, .19, 26, -30, pal("#2F7A55", .6)), (.0711, .13, .19, 26, 0, O.RED), (.0711, .13, .19, 26, 30, pal("#50627A", .6))):
        m.join(P.lathe([(r, z0), (r, z1)], c, max(1, round(a/28)), arc=a).turned("z", -90+mid-a/2))
    m.join(P.box(.10, .022, .005, O.BLACK).turned("y", -8).at(-.055, 0, .508)).join(P.box(.12, .020, .005, O.BLACK).turned("y", 12).at(-.050, 0, .542)).join(box(.004, 0, .526, .022, .028, .026, O.BLACK))
    m.join(P.tube([(.012, 0, .494), (.075, 0, .488), (.100, -.008, .430), (.094, -.010, .215)], .0085, O.BLACK, 6)).join(cyl(.011, .10, O.BLACK, 8, .018).flipped().moved(np.diag([1, 1, -1, 1])).at(.0935, -.010, .215))
    m.join(box(0, .077, .205, .052, .006, .40, STEEL)).join(box(0, .025, -.004, .07, .11, .006, STEEL)).join(box(0, -.074, .274, .034, .010, .030, STEEL))
    m.join(lathe([(.0725, .262), (.0725, .286)], O.DGREY, 16))
    for s in (-1, 1):
        m.join(box(s*.069, .052, .274, .006, .05, .022, O.DGREY))
    return m


def reel(r=.42):
    """Hose reel on a wall bracket, with its nozzle hung up."""
    m = box(0, -.02, 0, .5, .04, r*2.1, O.DGREY, .01)
    m.join(lathe([(r, .04), (r, .08), (r*.86, .08), (r*.86, .24), (r, .24), (r, .27), (r*.72, .27)], [O.RED, O.RED, HOSE, O.RED, O.RED, O.RED]).turned("x", 90))
    m.join(lathe([(r*.73, .262), (0, .262)], HOSE).turned("x", 90)).join(disc(.07, .33, STEEL, 12))
    for a in range(0, 360, 60):
        m.join(box(0, -.273, r*.52, .05, .012, r*.80, O.RED).turned("y", a))
    m.join(tube([(r*.6, -.16, -r*.6), (r*.95, -.16, -r*1.1), (r*.95, -.12, -r*1.9), (r*.5, -.08, -r*2.1), (r*.42, -.08, -r*1.5)], .024, HOSE, 8, .12))
    return m.join(cyl(.02, .2, "bare", 10, .034).at(r*.42, -.08, -r*1.5)).join(box(r*.42, -.04, -r*1.36, .09, .08, .03, STEEL))


def duct(ln, w=.5, h=.4, mat="darkmetal", every=1.2):
    """Air trunk along Y, middle of its top on the origin, flanged every so often."""
    m = box(0, ln/2, -h/2, w, ln, h, mat)
    for y in np.linspace(.03, ln-.03, max(2, round(ln/every)+1)):
        m.join(box(0, y, -h/2, w+.07, .05, h+.07, O.DGREY))
    return m


def tray(ln, w=.4, n=4):
    """Cable ladder along Y with its cables lying in it. Bottom on z = 0."""
    m = Mesh()
    for s in (-1, 1):
        m.join(box(s*w/2, ln/2, .04, .02, ln, .08, O.DGREY))
    for y in np.arange(.15, ln, 1.1):
        m.join(box(0, y, .012, w, .05, .02, O.DGREY))
    for i in range(n):
        r = (.03, .022, .034, .018)[i % 4]
        m.join(rod((-w/2+.07+(w-.14)*i/max(1, n-1), 0, .022+r), (-w/2+.07+(w-.14)*i/max(1, n-1), ln, .022+r), r, (O.BLACK, O.RED, HOSE, O.YELLOW)[i % 4], 6))
    return m


# ------------------------------------------------------------------ furniture
def lockers(w=1.2, h=1.8, d=.45, cols=2, rows=3, mat="sage", plinth=.08):
    """Steel lockers: plinth, body, and doors with hinges, louvres and a latch in a dark cup."""
    from .outfit import words                                    # outfit needs this module first
    m = box(0, .015, plinth/2, w-.04, d-.03, plinth, O.BLACK).join(box(0, 0, (h+plinth)/2, w, d, h-plinth, O.DGREY))
    m.join(box(0, 0, h-.012, w+.02, d+.05, .024, mat))
    cw, ch = w/cols, (h-plinth-.03)/rows
    for i in range(cols):
        for j in range(rows):
            x, z = -w/2+cw*(i+.5), plinth+ch*(j+.5)
            m.join(box(x, -d/2-.012, z, cw-.022, .024, ch-.022, mat))
            s, lz = cw/2-.075, min(0, ch/2-.2)
            m.join(quad(x+s, -d/2-.027, z+lz, .055, .13, O.BLACK)).join(box(x+s, -d/2-.034, z+lz, .018, .02, .085, STEEL))
            for e in ((-1, 1) if ch > .3 else ()):
                m.join(quad(x-cw/2+.020, -d/2-.028, z+e*ch*.34, .014, .06, STEEL))
            if ch > .38:
                for k in range(2):
                    m.join(quad(x-.02, -d/2-.030, z+ch/2-.09-k*.034, cw*.42, .020, "darkmetal", -28))
            if (i+j*2) % 3 == 1:
                m.join(quad(x-.02, -d/2-.0275, z-ch*.26, .07, .04, O.YELLOW))
                m.join(words(f"{i*rows+j+1:02d}", .028, O.BLACK).turned("x", 90).at(x-.02, -d/2-.029, z-ch*.26-.014))
    return m


def cupboards(w=3.6, h=.7, d=.3, n=6):
    """Wall cupboards on y = 0, middle of the bottom on z = 0, with a lit strip underneath."""
    m = box(0, -d/2, h/2, w, d, h, O.DGREY)
    for i in range(n):
        x = -w/2+w*(i+.5)/n
        m.join(box(x, -d-.010, h/2, w/n-.014, .02, h-.014, "sage", .006)).join(pull(.10, STEEL, .03).turned("y", 90).at(x+(w/n/2-.05)*(1 if i % 2 == 0 else -1), -d-.02, h*.28))
    return m.join(box(0, -d*.5, -.008, w*.9, .06, .016, "lightwarm"))


def seat(harness=True, arms=True):
    """Crew seat facing +Y, feet on z = 0, hip point near (0, 0, 0.52)."""
    m = soft(.40, .47, .11, O.SEAT, .045, .010).at(0, .03, .415).join(box(0, .02, .402, .50, .50, .035, O.DGREY, .01))
    b = chain(T(0, -.235, .54), rot("x", 10))
    m.join(box(0, -.075, .38, .50, .03, .80, O.DGREY, .01), b).join(quad(0, 0, 0, .38, .30, O.BLACK).turned("z", 180).at(0, -.093, .22), b).join(box(0, -.105, .52, .44, .03, .05, STEEL), b)
    for z, w, h, y in ((.19, .36, .36, 0), (.55, .36, .33, 0), (.87, .29, .19, .008)):
        m.join(soft(w, h, .11, O.SEAT, .04, .008).turned("x", 90).turned("z", 180).at(0, y-.055, z), b)
    for s in (-1, 1):
        m.join(soft(.10, .46, .14, O.SEAT, .035).turned("y", s*-12).at(s*.22, .03, .42)).join(soft(.10, .68, .13, O.SEAT, .035).turned("x", 90).turned("z", 180+s*18).at(s*.21, -.05, .37), b)
        m.join(rod((s*.07, -.055, .70), (s*.07, -.03, .87), .009, STEEL, 6), b)
        if harness:
            m.join(box(s*.085, .055, .40, .045, .006, .60, "canvas"), b).join(box(s*.085, .061, .46, .055, .010, .035, STEEL), b)
        if arms:
            m.join(tube([(s*.25, -.16, .41), (s*.31, -.16, .46), (s*.31, -.14, .655)], .013, O.DGREY, 6, .04)).join(box(s*.31, 0, .672, .06, .32, .04, O.SEAT, .015))
        m.join(box(s*.17, 0, .011, .05, .56, .022, "darkmetal")).join(box(s*.17, 0, .031, .036, .44, .02, STEEL))
        m.join(rod((s*.17, .17, .05), (s*.17, -.15, .39), .015, "darkmetal", 6)).join(rod((s*.145, -.17, .05), (s*.145, .15, .39), .015, "darkmetal", 6))
    m.join(box(0, -.27, .47, .34, .10, .12, O.DGREY))
    if harness:
        m.join(cyl(.034, .018, STEEL, 12).at(0, .10, .535)).join(cyl(.02, .006, O.RED, 10).at(0, .10, .552))
    return m


def chair():
    """Desk chair on four legs, facing +Y."""
    m = soft(.44, .42, .07, O.SEAT, .03, .01).at(0, .02, .435).join(soft(.42, .34, .06, O.SEAT, .028).turned("x", 98).turned("z", 180).at(0, -.255, .80)).join(quad(0, 0, 0, .40, .32, O.DGREY, 8).at(0, -.254, .80))
    m.join(box(0, .02, .425, .42, .40, .02, O.DGREY))
    for s in (-1, 1):
        m.join(tube([(s*.19, -.24, .006), (s*.19, -.19, .43), (s*.19, -.265, .92)], .013, STEEL, 8, .05)).join(rod((s*.19, .20, .006), (s*.19, .17, .425), .013, STEEL, 8))
    return m


def console(w=1.0, d=.45, h=.78, seed=5):
    """Desk on two pedestals with a sloped switch panel. The person sits on the -Y side."""
    m = box(0, 0, h-.03, w, d, .06, O.RIB, .012).join(box(0, d*.40, h*.5, w*.9, .03, h-.1, O.DGREY))
    for s in (-1, 1):
        m.join(box(s*(w/2-.07), .02, (h-.06)/2, .09, d-.08, h-.06, O.DGREY, .008))
    m.join(hatch(w*.4, .3, O.GREY, False).at(0, d*.385, h*.55))
    m.join(tube([(w*.2, d*.36, h*.45), (w*.2, d*.2, h*.3), (w*.26, d*.2, .012)], .02, HOSE, 6, .08))
    p = box(0, 0, 0, w*.9, .30, .04, O.BLACK, .008)
    if fine():
        rng = np.random.default_rng(seed)
        n = int(w*.8/.075)
        for i in range(n):
            for j in range(3):
                c = ("lightgreen", O.RED, O.TAG, O.DGREY, "lightamber")[int(rng.choice(5, p=(.10, .12, .32, .38, .08)))]
                if (i*2+j) % 5 == 0:
                    p.join(box(-w*.38+i*.075, -.09+j*.09, .030, .030, .040, .024, c))
                else:
                    p.join(quad(0, 0, 0, .034, .03, c, -90).at(-w*.38+i*.075, -.09+j*.09, .024))
    return m.join(p.turned("x", 28).at(0, d*.12, h+.075)).join(box(0, d*.38, h+.09, w*.9, .02, .19, O.DGREY))


def bed(w, ln, tuck=1):
    """Mattress, pillow and a blanket folded back, on z = 0. Head at +Y."""
    b = ln*.60
    m = soft(w, ln, .13, SHEET, .04).join(soft(w*.74, .34, .12, SHEET, .06, .02).at(0, ln/2-.23, .10))
    return m.join(soft(w+.03, b, .152, BLANKET, .045, .008).at(0, -ln/2+b/2-.012, 0)).join(fold(w+.036, .17, .160).at(0, -ln/2+b-.08, 0))


def fold(w, d, h, r=.045):
    """The sheet turned back over the blanket: a band across the bed."""
    p = [(-w/2, .02), (-w/2, h-r), (-w/2+r, h), (w/2-r, h), (w/2, h-r), (w/2, .02)]
    v = [(x, y, z) for y in (-d/2, d/2) for x, z in p]+[(x*.985, y, z-.02) for y in (-d/2, d/2) for x, z in p]
    f = [(i, 6+i, 7+i, i+1) for i in range(5)]
    return Mesh().add(v, f, SHEET, smooth=True).add(v, [(12+i, i, i+1, 13+i) for i in range(5)]+[(6+i, 18+i, 19+i, 7+i) for i in range(5)], SHEET)


def bunks(n=3, w=.8, ln=1.95, gap=.82, base=.28, side=-1, ladder=True):
    """Stack of bunks along Y, head at +Y, open side towards side*X. The far side is closed by a panel."""
    m, top = Mesh(), base+n*gap-.20
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(box(a*(w/2-.025), b*(ln/2-.025), top/2, .05, .05, top, O.DGREY))
    for k in range(n):
        z = base+k*gap
        for s in (-1, 1):
            m.join(box(s*(w/2-.02), 0, z, .04, ln-.1, .10, O.RIB))
        m.join(box(0, 0, z-.01, w-.08, ln-.10, .02, "darkmetal")).join(bed(w-.10, ln-.12).at(0, 0, z))
        m.join(box(-side*(w/2-.012), 0, z+.30, .012, ln-.1, .42, O.RIB))                              # panel between neighbours
        m.join(box(0, ln/2-.012, z+.23, w-.1, .012, .56, O.RIB)).join(box(0, -ln/2+.012, z+.06, w-.1, .012, .22, O.RIB))
        if k:                                                    # board so nobody rolls out
            x = side*(w/2-.005)
            m.join(tube([(x, -.25, z+.03), (x, -.25, z+.27), (x, .55, z+.27), (x, .55, z+.03)], .014, O.YELLOW, 4, .05))
        m.join(box(-side*(w/2-.05), ln/2-.10, z+.50, .06, .10, .04, O.BLACK)).join(quad(0, 0, 0, .04, .08, "lightwarm", 90).at(-side*(w/2-.05), ln/2-.10, z+.478))
    if ladder and n > 1:
        x, y = side*(w/2+.05), -ln/2+.28
        h = base+(n-1)*gap+.30
        m.join(tube([(x, y-.15, .004), (x, y-.15, h), (x, y+.15, h), (x, y+.15, .004)], .015, O.YELLOW, 6, .06))
        for e in (-.15, .15):
            for k in range(1, n):
                m.join(box(x-side*.04, y+e, base+k*gap, .08, .03, .03, O.YELLOW))
        for z in np.arange(.25, base+(n-1)*gap+.1, .27):
            m.join(rung((x, y-.15, z), (x, y+.15, z), .015, O.YELLOW))
    return m


def tag(i, w=.12):
    """One of the stores' printed labels, stuck flat on y = 0, middle on the origin."""
    return spine("ostrell", f"tag_{i % 24+1:02d}", w, w*.583).at(0, -.0045, -w*.29)


def curtain(ln, h, folds=None, mat=CLOTH, seed=1):
    """Hanging cloth along Y in soft folds, both sides, top at z = 0, with its rings on a rail 5 cm above."""
    k = folds or max(3, round(ln/.16))
    n, rng = k*4, np.random.default_rng(seed)
    y = np.linspace(-ln/2, ln/2, n+1)
    a = .035*np.sin(np.linspace(0, 2*math.pi*k, n+1))
    v = [(a[i]*f+rng.normal(0, .003), y[i], z) for z, f in ((0, .6), (-h, 1.2)) for i in range(n+1)]
    w = n+1
    f = [(r*w+i, r*w+i+1, (r+1)*w+i+1, (r+1)*w+i) for r in range(1) for i in range(n)]
    m = Mesh().add(v, f, mat, smooth=True).join(Mesh().add([(x-.004, q, z) for x, q, z in v], [g[::-1] for g in f], mat, smooth=True))
    for i in range(k):
        q = -ln/2+ln*(i+.5)/k
        m.join(P.tube([(.034*math.cos(t), 0, .034*math.sin(t)) for t in np.linspace(0, 2*math.pi, 7)], .004, STEEL, 3).at(0, q, .030))
    return m


def rail(ln, drop=.4):
    """Curtain rail along Y at z = 0.05 on droppers from a ceiling `drop` above it."""
    m = rod((0, -ln/2, .05), (0, ln/2, .05), .014, STEEL, 8)
    for y in (-ln/2, ln/2):
        m.join(box(0, y, .05, .045, .03, .045, O.DGREY, .006))
    for y in (-ln/2+.05, ln/2-.05):
        m.join(rod((0, y, .05), (0, y, .05+drop), .010, STEEL, 6)).join(cyl(.03, .01, STEEL, 10).at(0, y, .04+drop))
    return m


def table(w, d, h=.76, top=O.RIB, legs=2):
    """Table on steel legs with a rail under the top."""
    m = box(0, 0, h-.022, w, d, .044, top, .012)
    xs = np.linspace(-w/2+.10, w/2-.10, legs)
    for x in xs:
        for s in (-1, 1):
            m.join(box(x, s*(d/2-.08), (h-.044)/2, .05, .05, h-.044, O.DGREY)).join(cyl(.035, .012, O.BLACK, 8).at(x, s*(d/2-.08), 0))
        m.join(box(x, 0, h-.075, .04, d-.2, .06, O.DGREY)).join(box(x, 0, .14, .03, d-.2, .03, O.DGREY))
    for s in (-1, 1):
        m.join(box(0, s*(d/2-.08), h-.075, w-.2, .03, .06, O.DGREY))
    return m


def bench(w=1.6, d=.36, h=.46):
    """Padded bench along X."""
    k = max(1, round(w/1.4))
    m = box(0, 0, h-.075, w, d-.05, .03, O.DGREY)
    for i in range(k):
        m.join(soft(w/k-.012, d, .07, O.SEAT, .03, .006).at(-w/2+w*(i+.5)/k, 0, h-.065))
    for x in np.linspace(-w/2+.15, w/2-.15, max(2, round(w/2)+1)):
        for s in (-1, 1):
            m.join(rod((x, s*(d/2-.10), h-.09), (x, s*(d/2-.04), .004), .016, O.DGREY, 6))
        m.join(rod((x, -d/2+.07, .16), (x, d/2-.07, .16), .012, O.DGREY, 6))
    return m


def plate(r=.13):
    return lathe([(0, .010), (r*.62, .010), (r, .024), (r*.6, .002)][::-1], O.TAG, 18)


def counter(w=2.0, d=.6, h=.92, sink=.26, hob=-.28):
    """Galley counter: drawers and cupboards, a sunk sink with its tap, and a hob with four rings. Places as shares of the width."""
    n = max(2, round(w/.6))
    m = box(0, .03, .05, w-.02, d-.06, .10, O.BLACK).join(box(0, 0, (h-.04+.10)/2, w, d, h-.14, O.DGREY))
    for i in range(n):
        x, cw = -w/2+w*(i+.5)/n, w/n
        if i % 3 == 1:
            for k in range(3):
                m.join(box(x, -d/2-.010, .24+k*.245, cw-.016, .02, .225, "sage", .005)).join(pull(.16, STEEL).at(x, -d/2-.02, .27+k*.245))
        else:
            m.join(box(x, -d/2-.010, .486, cw-.016, .02, .72, "sage", .005)).join(pull(.16, STEEL).at(x, -d/2-.02, .77))
    sx, tw = w*sink if sink is not None else None, .025
    if sx is None:
        m.join(box(0, 0, h-.02, w+.02, d+.04, .04, "bare", .008))
    else:                                                        # the top is four pieces round the bowl
        a, b = sx-.23, sx+.23
        for x0, x1 in ((-w/2-.01, a), (b, w/2+.01)):
            m.join(box((x0+x1)/2, 0, h-.02, x1-x0, d+.04, .04, "bare"))
        for y0, y1 in ((-d/2-.02, -.17), (.17, d/2+.02)):
            m.join(box(sx, (y0+y1)/2, h-.02, .46, y1-y0, .04, "bare"))
        m.join(P.box(.46, .34, .16, "bare", 0, (sx, 0, h-.09)).flipped()).join(cyl(.03, .004, O.BLACK, 12).at(sx, 0, h-.168))
        m.join(cyl(.026, .03, STEEL, 12).at(sx, .24, h)).join(tube([(sx, .24, h), (sx, .24, h+.30), (sx, .06, h+.30), (sx, .06, h+.24)], .013, STEEL, 10, .07))
        for e in (-1, 1):
            m.join(cyl(.018, .045, STEEL, 8).at(sx+e*.10, .24, h)).join(box(sx+e*.10, .235, h+.05, .06, .014, .012, O.RED if e < 0 else pal("#3F6F8A", .5)))
    if hob is not None:
        x = w*hob
        m.join(box(x, 0, h+.005, .58, .46, .012, O.BLACK, .003))
        for a in (-.14, .14):
            for b in (-.10, .10):
                m.join(lathe([(.085, .010), (.085, .017), (.072, .017), (.072, .010)], CAST, 16).at(x+a, b, h)).join(lathe([(.045, .010), (.045, .017), (.032, .017), (.032, .010)], CAST, 12).at(x+a, b, h))
        for a in (-.18, -.06, .06, .18):
            m.join(disc(.018, .03, O.BLACK, 10).at(x+a, -d/2-.02, h-.02))
    return m


def mug(color="#C9C4B4", n=8):
    c = pal(color, .45)
    m = P.lathe([(0, .012), (.035, .012), (.036, .09), (.040, .09), (.039, 0)][::-1], c, n)
    return m.join(P.tube([(.037, 0, .076), (.064, 0, .070), (.064, 0, .030), (.037, 0, .022)], .006, c, 4))


def kettle(mat):
    m = cyl(.115, .012, O.BLACK, 16).join(lathe([(.108, 0), (.128, .02), (.130, .07), (.112, .14), (.070, .175), (.060, .18), (.056, .186), (.030, .198), (.012, .20)], mat, 24).at(0, 0, .012))
    m.join(lathe([(.007, 0), (.015, .012), (.012, .024), (0, .028)], O.BLACK, 10).at(0, 0, .210))
    m.join(tube([(-.085, 0, .155), (-.10, 0, .29), (.10, 0, .29), (.085, 0, .155)], .008, STEEL, 8, .06)).join(rod((-.06, 0, .29), (.06, 0, .29), .014, O.BLACK, 10))
    return m.join(tube([(0, .10, .07), (0, .165, .11), (0, .185, .165)], .015, mat, 10, .03))


def pans(n=5, seed=2):
    """Pans on hooks from a bar on the wall, bar at z = 0, 0.42 m apart."""
    w = (n-1)*.42
    m = rod((-w/2-.12, -.06, 0), (w/2+.12, -.06, 0), .010, STEEL, 8)
    for x in (-w/2-.08, w/2+.08):
        m.join(box(x, -.03, 0, .03, .06, .04, STEEL))
    for i in range(n):
        x, r = -w/2+i*.42, .10+.02*(i % 3)
        c = ("bare", "darkmetal", COPPER)[i % 3]
        m.join(tube([(x, -.06, .012), (x, -.075, 0), (x, -.06, -.035), (x, -.045, -.03)], .004, STEEL, 5, .01))
        m.join(box(x, -.058, -.12, .024, .008, .18, c))
        m.join(lathe([(0, 0), (r*.92, 0), (r, .012), (r, .055), (r*.96, .055), (r*.88, .010), (0, .008)][::-1], c, 20).turned("x", 90).at(x, -.012, -.20-r))
    return m


# ------------------------------------------------------------------ stores
def carton(w, d, h, mat, k=0, label=None):
    """One thing on a shelf, front at -Y, standing on z = 0: case, drum, can or crate, by k. label: which stores tag it carries."""
    if k == 1:                                                   # drum
        r = min(w, d)/2
        m = lathe([(r, 0), (r, h), (r*.93, h-.012), (0, h-.012)], mat, 16)
        return m.join(cyl(.025, .012, O.BLACK, 8).at(r*.5, 0, h-.012))
    if k == 2:                                                   # jerrycan pair
        m = Mesh()
        for s in (-1, 1):
            x = s*w/4
            m.join(box(x, 0, h*.42, w/2-.03, d*.8, h*.84, mat, .02)).join(box(x, 0, h*.93, .03, d*.45, .03, mat)).join(cyl(.025, .05, O.BLACK, 6).at(x, -d*.30, h*.82))
            for y in (-.2, .2):
                m.join(box(x, y*d, h*.88, .03, .03, .08, mat))
            m.join(quad(x, -d*.4-.006, h*.42, .02, h*.55, O.BLACK))
        return m
    m = box(0, 0, h*.42, w, d, h*.84, mat).join(box(0, 0, h*.92, w+.012, d+.012, h*.14, mat))
    for s in (-1, 1) if w > .5 else ():
        m.join(quad(s*w*.28, -d/2-.012, h*.83, .05, .075, STEEL))
    kind = (label or 0) % 3
    if kind == 0:                                                # two straps round it, drawn tight
        for x in (w*.22, w*.40):
            m.join(box(x, 0, h*.495, .03, d+.022, h*1.01, O.BLACK))
    elif kind == 1:                                              # a slatted crate: dark gaps and corner battens
        for z in (.18, .36, .68):
            m.join(quad(w*.16, -d/2-.006, h*z, w*.56, h*.035, O.BLACK))
        for x in (-w/2+.022, w/2-.022):
            m.join(quad(x, -d/2-.008, h*.42, .044, h*.84, O.DGREY))
    else:                                                        # a case with a hand hold and steel corners
        m.join(box(w*.22, -d/2-.008, h*.40, .17, .016, .055, O.BLACK)).join(box(w*.22, -d/2-.020, h*.41, .13, .012, .018, STEEL))
        for x in (-w/2+.03, w/2-.03):
            for z in (h*.045, h*.795):
                m.join(quad(x, -d/2-.008, z, .064, min(.064, h*.22), STEEL))
    if label is None:
        return m.join(quad(0, -d/2-.004, h*.62, .12, .035, O.BLACK))
    return m.join(tag(label, .15).at(-w/2+.12, -d/2, h*.52))


def shelf(w=2.4, h=2.1, d=.5, levels=4, seed=1, what="boxes"):
    """Steel shelving on feet, braced behind. Front faces -Y."""
    rng, m = np.random.default_rng(seed), Mesh()
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = a*(w/2-.02), b*(d/2-.02)
            m.join(box(x, y, h/2, .04, .04, h, O.DGREY))
            for z in np.arange(.2, h-.05, .32) if b < 0 else ():
                m.join(quad(x, y-.023, z, .012, .06, O.BLACK))
    ln = math.hypot(w-.05, h-.3)
    for s in (-1, 1):
        m.join(P.box(ln, .006, .03, O.DGREY).turned("y", s*math.degrees(math.atan2(h-.3, w-.05))).at(0, d/2+.003, h/2))
    for k in range(levels):
        z = .12+k*(h-.2)/levels
        m.join(box(0, 0, z, w-.01, d-.01, .03, O.RIB)).join(box(0, -d/2+.008, z-.005, w-.08, .016, .05, O.RIB))
        x, top = -w/2+.08, (h-.2)/levels-.1
        while x < w/2-.2:
            if what == "sheets":                                 # box files, each with a finger hole
                hh = min(.30, top)*float(rng.uniform(.90, 1))
                c = ("#C9C1AC", "#7D8680", "#A9834A", "#6E7F88")[int(rng.integers(4))]
                a, b, y0, y1, t = x+.001, x+.069, -d/2+.045, -d/2+.295, z+.015+hh
                m.add([(a, y0, z), (b, y0, z), (b, y0, t), (a, y0, t), (a, y1, z), (b, y1, z), (b, y1, t), (a, y1, t)], [(0, 1, 2, 3), (3, 2, 6, 7), (4, 0, 3, 7), (1, 5, 6, 2), (5, 4, 7, 6)], pal(c, .85))   # with a back: some shelves stand free
                m.join(quad(x+.035, -d/2+.041, z+.08, .026, .026, O.BLACK)).join(quad(x+.035, -d/2+.041, z+hh*.72, .044, .05, FACE))
                x += .078 if rng.random() > .12 else .24
            else:
                q = int(rng.choice(5, p=(.44, .14, .12, .15, .15)))
                kind = q if q < 3 else 0
                ww = .36 if kind == 1 else float(rng.uniform(.46, .80))
                hh = float(rng.uniform(.62, .95))*top
                c = ("sage", O.RIB, CARD, O.DGREY, pal("#6E7F88", .7))[int(rng.integers(5))]
                if x+ww > w/2-.05:
                    break
                m.join(carton(ww, d*.78, hh, c if kind != 2 else (O.RED, "sage")[int(rng.integers(2))], kind, seed*5+len(m.f)).at(x+ww/2, .01, z+.015))
                x += ww+.05+(.25 if rng.random() < .1 else 0)
    return m


def cart(drawers=4):
    """Yellow tool trolley, 1.1 x 0.6: drawers, a lipped top with tools on it, a push bar and four castors."""
    m = box(0, 0, .51, 1.06, .56, .66, O.YELLOW, .02).join(box(0, 0, .85, 1.10, .60, .03, O.DGREY, .006))
    for s in (-1, 1):
        m.join(box(0, s*.29, .885, 1.10, .02, .05, O.DGREY)).join(box(s*.54, 0, .885, .02, .56, .05, O.DGREY))
    h = .60/drawers
    for k in range(drawers):
        z = .21+h*(k+.5)
        m.join(box(-.02, -.288, z, .94, .02, h-.02, O.YELLOW, .004)).join(box(-.02, -.306, z+h*.22, .78, .022, .022, O.BLACK, .004))
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = a*.44, b*.21
            m.join(box(x, y, .165, .09, .09, .02, STEEL)).join(cyl(.07, .04, O.BLACK, 16).turned("x", 90).at(x, y+.02, .07)).join(cyl(.03, .05, STEEL, 10).turned("x", 90).at(x, y+.025, .07))
            for s in (-1, 1):
                m.join(box(x, y+s*.032, .115, .035, .008, .10, STEEL))
    m.join(tube([(.53, -.22, .78), (.72, -.22, .98), (.72, .22, .98), (.53, .22, .78)], .015, O.BLACK, 8, .05))
    m.join(spanner(.24).turned("z", 25).at(-.2, .05, .866)).join(spanner(.18).turned("z", 8).at(-.05, .1, .866))
    return m.join(cyl(.05, .11, O.RED, 12).at(.28, .14, .866)).join(cyl(.012, .05, STEEL, 8).at(.28, .14, .976)).join(box(.25, -.10, .885, .2, .14, .04, "sage", .006))


def spanner(ln=.2):
    """Open-ended spanner lying along X."""
    m = box(0, 0, .005, ln*.74, ln*.10, .010, STEEL)
    for s in (-1, 1):
        x = s*ln*.40
        m.join(box(x, 0, .006, ln*.10, ln*.22, .012, STEEL))
        for e in (-1, 1):
            m.join(P.box(ln*.13, ln*.07, .012, STEEL).at(x+s*ln*.10, e*ln*.075, .006))
    return m


def workbench(w=2.4, d=.7, h=.92):
    """Steel bench with drawers, a vice and a tool board behind it."""
    m = box(0, 0, h-.03, w, d, .06, "wood", .01).join(box(0, .02, .16, w-.1, d-.1, .03, O.RIB))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(box(a*(w/2-.05), b*(d/2-.06), (h-.06)/2, .07, .07, h-.06, O.DGREY))
    for k in range(3):
        m.join(box(w/2-.40, -.01, .30+k*.2, .56, d-.08, .19, O.DGREY)).join(box(w/2-.40, -d/2+.02, .30+k*.2, .54, .02, .175, "sage", .005)).join(pull(.16, STEEL).at(w/2-.40, -d/2+.01, .32+k*.2))
    v = box(0, .03, .03, .16, .26, .06, CAST, .008).join(box(0, .05, .10, .13, .10, .10, CAST, .012)).join(box(0, -.07, .12, .17, .035, .09, CAST, .008)).join(box(0, .012, .12, .17, .03, .09, CAST, .008))
    v.join(rod((0, -.20, .09), (0, .02, .09), .014, STEEL, 8)).join(rod((-.10, -.19, .09), (.10, -.19, .09), .007, STEEL, 6))
    for s in (-1, 1):
        v.join(cyl(.011, .016, STEEL, 8).turned("y", 90).at(s*.10-.008, -.19, .09))
    m.join(v.at(-w/2+.35, -d/2+.17, h))
    b = box(0, 0, .34, w-.2, .03, .62, O.DGREY).join(screws(corners(w-.2, .62, -.015, .04, True)).at(0, 0, .34))
    rng = np.random.default_rng(3)
    for i, x in enumerate(np.arange(-w/2+.22, w/2-.2, .16)):
        b.join(box(x, -.03, .55, .012, .03, .012, STEEL))
        if i % 4 == 0:                                           # hammer
            b.join(rod((x, -.04, .24), (x, -.04, .52), .013, "wood", 8)).join(box(x, -.04, .535, .12, .03, .035, CAST, .006))
        elif i % 4 == 3:                                         # screwdriver
            b.join(rod((x, -.04, .42), (x, -.04, .54), .016, O.RED, 8)).join(rod((x, -.04, .27), (x, -.04, .43), .005, STEEL, 6))
        else:
            b.join(spanner(float(rng.uniform(.18, .30))).turned("z", 90).turned("x", 90).at(x, -.022, .42))
    for s in (-1, 1):                                            # the board stands on two posts behind the bench
        m.join(box(s*(w/2-.3), d/2-.005, h/2+.35, .05, .02, h+.54, STEEL))
    return m.join(b.at(0, d/2+.02, h+.04))


def gunrack(w=1.2, n=6):
    """Rifles standing in a wall rack, back on y = 0.05."""
    m = box(0, .035, .85, w, .03, 1.5, "darkmetal").join(box(0, -.11, .10, w, .32, .20, "sage", .01)).join(box(0, -.05, 1.18, w, .20, .04, O.RIB, .006))
    for s in (-1, 1):
        m.join(box(s*(w/2-.015), -.04, .85, .03, .18, 1.5, O.RIB))
    for i in range(n):
        x = -w/2+w*(i+.5)/n
        g = box(0, 0, .52, .040, .075, .28, O.BLACK, .006).join(box(0, .005, .80, .044, .055, .30, O.DGREY, .006)).join(rod((0, .008, .94), (0, .008, 1.16), .010, STEEL, 8))
        g.join(cyl(.016, .05, O.BLACK, 8).at(0, .008, 1.14)).join(box(0, .040, .66, .022, .012, .52, O.BLACK))
        for z in (.72, .79, .86):
            g.join(box(0, .005, z, .046, .026, .032, O.BLACK))
        g.join(P.box(.030, .15, .055, O.BLACK).turned("x", -12).at(0, -.10, .56)).join(P.box(.030, .11, .036, O.SEAT).turned("x", 28).at(0, -.075, .42))
        g.join(rod((0, .02, .39), (0, .02, .21), .012, STEEL, 6)).join(rod((0, -.03, .39), (0, -.075, .21), .010, STEEL, 6)).join(box(0, -.03, .212, .034, .13, .024, O.SEAT, .006))
        m.join(g.at(x, -.09, 0)).join(box(x, -.155, 1.18, .07, .012, .05, O.ORANGE))
    return m


def torpedo(ln=4.2, r=.3):
    """Along Y with its nose at +Y, resting on z = 0."""
    grey, dark = pal("#8B8E90", .45, .4), pal("#5C6063", .5, .4)
    b = lathe([(r*.58, 0), (r*.86, .22), (r, .44), (r, ln-.95)], grey, 24)
    b.join(lathe([(r, ln-.95), (r*.97, ln-.60), (r*.86, ln-.34), (r*.70, ln-.20)], dark, 24)).join(lathe([(r*.70, ln-.20), (r*.60, ln-.10), (r*.34, ln-.02), (0, ln)], O.BLACK, 24))
    b.join(lathe([(r*.56, 0), (r*.26, .16), (0, .17)][::-1], "throat", 20))
    for y, c in ((1.35, O.YELLOW), (ln-1.35, O.YELLOW)):
        b.join(lathe([(r+.004, y-.05), (r+.004, y+.05)], c, 24))
    m = lie(b)
    for a in (45, 135, 225, 315):
        f = P.slab([(0, 0), (.13, .02), (.13, .22), (0, .46)], -.011, .011, dark).moved(np.array([[0, 0, 1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.0]]))
        m.join(f.at(0, .06, r*.84).turned("y", a))
    for y in (ln*.40, ln*.66):                                   # hatches and lifting lugs
        m.join(box(r+.002, y, 0, .012, .26, .16, dark)).join(box(0, y, r+.012, .04, .10, .03, STEEL, .005))
    return m.at(0, -ln/2, r)


def wheel(r=.22, mat=O.RED, stem=.12):
    """Hand wheel facing -Y on its stem."""
    k = 12
    m = P.tube([(r*math.cos(t), -stem, r*math.sin(t)) for t in np.linspace(0, 2*math.pi, k+1)], max(.009, r*.07), mat, 5)
    for a in (0, 60, 120):
        c, s = r*math.cos(math.radians(a)), r*math.sin(math.radians(a))
        m.join(rod((-c, -stem, -s), (c, -stem, s), max(.006, r*.05), mat, 4))
    h = max(.03, r*.13)                                          # the hub covers the crossing of the spokes
    return m.join(disc(r*.22, h, mat, 8).at(0, -stem+h*.4, 0)).join(disc(r*.10, stem+h, STEEL, 6))


def valve(r=.1, turn=.2):
    """Gate valve on an upright pipe of radius r, wheel towards -Y, middle on the origin."""
    m = lathe([(r, -r*2.2), (r*1.7, -r*2.2), (r*1.7, -r*1.8), (r*1.4, -r*1.1), (r*1.4, r*1.1), (r*1.7, r*1.8), (r*1.7, r*2.2), (r, r*2.2)], CAST, 18)
    m.join(lathe([(r*.95, 0), (r*.95, r*2.0), (r*1.3, r*2.0), (r*1.3, r*2.35), (r*.5, r*2.35), (r*.4, r*3.3), (0, r*3.3)], CAST).turned("x", 90))
    for a in np.linspace(0, 2*math.pi, 6, endpoint=False):
        m.join(quad(r*1.05*math.cos(a), -r*2.35-.004, r*1.05*math.sin(a), r*.24, r*.24, STEEL))
    return m.join(wheel(turn, O.RED, r*4.2))


# ------------------------------------------------------------------ washroom and sick bay
def toilet():
    m = lathe([(.11, 0), (.12, .02), (.105, .16), (.17, .36), (.19, .40), (.19, .415), (.13, .415), (.10, .30), (.03, .24), (0, .24)], "bare", 24).moved(np.diag([1, 1.22, 1, 1])).at(0, -.14, 0)
    m.join(lathe([(.195, .416), (.195, .434), (.185, .440), (.128, .438), (.125, .416)], O.SEAT, 24).moved(np.diag([1, 1.22, 1, 1])).at(0, -.14, 0))
    m.join(soft(.40, .46, .035, O.SEAT, .02).turned("x", 82).at(0, .12, .68)).join(box(0, .17, .62, .44, .14, .62, O.RIB, .015)).join(box(0, .13, .24, .16, .22, .14, "bare", .02))
    m.join(box(.10, .095, .86, .08, .012, .05, STEEL, .004)).join(box(-.09, .095, .86, .05, .012, .05, STEEL, .004))
    return m.join(rod((-.42, .02, .70), (-.30, .02, .70), .05, SHEET, 14)).join(tube([(-.21, .16, .70), (-.27, .16, .70), (-.27, .02, .70), (-.44, .02, .70)], .007, STEEL, 6, .02))


def basin():
    """Basin, mirror with a light, soap and towel; back on y = 0.22, rim 0.86 up."""
    CHINA = pal("#D6D8D4", .22)
    m = lathe([(.05, .70), (.17, .78), (.20, .86), (.185, .862), (.15, .80), (.03, .765), (0, .765)], CHINA, 24).moved(np.diag([1.1, .85, 1, 1])).at(0, .02, 0)
    m.join(box(0, .15, .83, .46, .14, .07, CHINA, .012)).join(cyl(.022, .003, O.BLACK, 10).at(0, .02, .766))
    m.join(tube([(0, .02, .70), (0, .02, .56), (0, .10, .52), (0, .22, .52)], .02, STEEL, 8, .05)).join(tube([(0, .15, .86), (0, .15, .99), (0, .03, .985)], .012, STEEL, 8, .04))
    for e in (-1, 1):
        m.join(cyl(.016, .04, STEEL, 8).at(e*.09, .15, .865)).join(box(e*.09, .14, .91, .045, .012, .010, O.RED if e < 0 else pal("#3F6F8A", .5)))
    m.join(box(0, .205, 1.50, .44, .02, .56, O.RIB, .006)).join(box(0, .193, 1.50, .40, .006, .52, pal("#AEB6B8", .06, 1))).join(box(0, .17, 1.82, .40, .08, .05, O.RIB, .01)).join(box(0, .17, 1.792, .34, .05, .008, "light"))
    m.join(box(.17, .13, .895, .06, .045, .05, SHEET, .012)).join(rod((.30, .22, 1.06), (.30, -.02, 1.06), .009, STEEL, 6))
    return m.join(P.box(.05, .20, .40, CLOTH, .018, (.30, .09, .875)))


def shower(side=1, w=.9):
    """Shower for a wall on the side*X side, w wide in Y: tray with a lip and drain, mixer, hose and rose. Middle of the tray on the origin."""
    m = box(0, 0, .03, .9, w, .06, "bare")
    for a, b, sx, sy in ((0, -w/2+.02, .9, .04), (0, w/2-.02, .9, .04), (-side*.43, 0, .04, w-.08)):
        m.join(box(a, b, .075, sx, sy, .03, "bare"))
    m.join(cyl(.05, .006, "darkmetal", 14).at(0, 0, .06))
    x = side*.44
    m.join(box(x-side*.01, 0, 1.08, .05, .26, .06, STEEL, .01))
    for e in (-.09, .09):
        m.join(cyl(.026, .04, O.BLACK, 10).turned("y", -90*side).at(x-side*.035, e, 1.08))
    m.join(tube([(x-side*.02, 0, 1.10), (x-side*.02, 0, 2.12), (x-side*.30, 0, 2.14), (x-side*.30, 0, 2.09)], .011, STEEL, 8, .06))
    m.join(lathe([(.075, 0), (.08, .012), (.02, .035), (0, .035)], STEEL, 18, True).at(x-side*.30, 0, 2.055))
    m.join(box(x-side*.02, 0, 1.75, .04, .05, .03, STEEL)).join(box(x-side*.040, -.28, 1.15, .10, .22, .012, STEEL)).join(cyl(.028, .13, pal("#7FA0A8", .5), 10).at(x-side*.05, -.30, 1.156))
    return m


def medbed():
    """Sick bay bed along Y, head at +Y, on a column with brakes, with side rails, and instruments on an arm at the head."""
    m = box(0, 0, .16, .50, 1.50, .12, O.DGREY, .02).join(box(0, 0, .36, .34, .60, .30, O.RIB, .015)).join(box(0, 0, .55, .80, 2.0, .10, O.RIB, .02))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(cyl(.055, .035, O.BLACK, 14).turned("y", 90).at(a*.22-.017, b*.62, .055))
        m.join(tube([(a*.41, -.45, .56), (a*.41, -.45, .84), (a*.41, .35, .84), (a*.41, .35, .56)], .013, STEEL, 8, .05)).join(rod((a*.41, -.45, .72), (a*.41, .35, .72), .009, STEEL, 6))
    m.join(bed(.72, 1.9).at(0, 0, .60)).join(box(0, .985, .74, .78, .03, .34, O.GREY, .012)).join(box(0, -.985, .70, .78, .03, .26, O.GREY, .012))
    m.join(tube([(.30, 1.02, .12), (.30, 1.02, 1.46), (.10, 1.02, 1.52)], .02, STEEL, 8, .08)).join(box(.30, 1.0, .12, .10, .14, .04, O.DGREY))
    h = box(0, .02, 0, .50, .10, .34, O.GREY, .02).join(box(-.07, -.033, .03, .30, .008, .22, "screen")).join(box(-.07, -.038, .06, .26, .002, .006, "lightgreen")).join(box(-.12, -.038, -.01, .14, .002, .006, "lightamber"))
    for k in range(4):
        h.join(disc(.016, .02, O.BLACK, 8).at(.17, -.03, .11-k*.07))
    m.join(h.at(-.02, .98, 1.50))
    return m.join(tube([(.05, .94, 1.36), (.16, .85, 1.1), (.22, .72, .78)], .006, O.RED, 5, .1))


def drip():
    """Drip stand on five castors."""
    m = rod((0, 0, .08), (0, 0, 1.9), .012, STEEL, 8)
    for a in range(0, 360, 72):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.join(rod((0, 0, .10), (.24*c, .24*s, .06), .010, STEEL, 6)).join(cyl(.025, .018, O.BLACK, 10).turned("x", 90).at(.24*c, .24*s+.009, .025))
    m.join(tube([(-.13, 0, 1.86), (-.12, 0, 1.90), (.12, 0, 1.90), (.13, 0, 1.86)], .007, STEEL, 6, .02))
    return m.join(F.pad(.10, .03, .20, pal("#B9C9C4", .3), .014, 0, 0, 1, 2).at(.12, 0, 1.74)).join(tube([(.12, 0, 1.64), (.10, .02, 1.3), (.02, .03, 1.05), (0, .03, 1.2)], .004, CREAM, 5, .1)).join(box(0, .035, 1.22, .09, .06, .13, O.GREY, .01)).join(box(0, .002, 1.24, .05, .004, .03, "lightgreen"))


def trolley():
    """Instrument trolley, 0.8 x 0.5: two steel trays, bowls and bottles."""
    m = Mesh()
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(rod((a*.37, b*.22, .07), (a*.37, b*.22, .94), .012, STEEL, 8)).join(cyl(.035, .025, O.BLACK, 12).turned("x", 90).at(a*.37, b*.22+.012, .035)).join(box(a*.37, b*.22, .075, .03, .04, .02, STEEL))
    for z in (.32, .84):
        m.join(box(0, 0, z, .74, .44, .012, "bare"))
        for s in (-1, 1):
            m.join(box(0, s*.22, z+.02, .74, .008, .05, "bare")).join(box(s*.37, 0, z+.02, .008, .44, .05, "bare"))
    m.join(lathe([(.05, 0), (.10, .06), (.095, .06), (.045, .008), (0, .008)], "bare", 18).at(-.2, .05, .846))
    for i, c in enumerate(("#7D5A32", "#B9C9C4", "#7FA0A8")):
        m.join(lathe([(.028, 0), (.03, .01), (.03, .09), (.012, .11), (.012, .125)], pal(c, .3), 12).at(.1+i*.075, .12, .846)).join(cyl(.015, .02, FACE, 10).at(.1+i*.075, .12, .968))
    for i in range(4):
        m.join(rod((.04+i*.05, -.14, .852), (.05+i*.05, .02, .852), .004, STEEL, 5))
    return m.join(box(-.1, 0, .40, .36, .28, .14, FACE, .02)).join(box(.22, .05, .37, .16, .2, .08, SHEET, .02))


# ------------------------------------------------------------------ machines
def panel(w=.8, h=.6, seed=1):
    """Machine's own control panel: gauges on top, lamps, switches and a big red stop."""
    m = box(0, -.05, 0, w, .10, h, O.DGREY, .015).join(box(0, -.103, 0, w-.05, .008, h-.05, O.BLACK)).join(screws(corners(w, h, -.10, .013), .009))
    n = max(2, int(w/.24))
    for i in range(n):
        m.join(gauge(.075, 50*(i % 3-1)+15*seed).at(-w/2+w*(i+.5)/n, -.105, h*.24))
    c = ("lightgreen", "lightgreen", "lightamber", "lightgreen", O.RED, "lightgreen")
    m.join(lamps([c[(i*seed+i) % 6] for i in range(n*2)], w*.8/(n*2), .024).at(-w*.02, -.105, -.02))
    for i in range(n*2-1):
        x = -w*.40+i*w*.8/(n*2)
        m.join(box(x, -.112, -h*.24, .034, .012, .05, CAST)).join(rod((x, -.115, -h*.24), (x, -.145, -h*.24+(.02 if i % 3 else -.02)), .006, O.TAG, 5))
    return m.join(disc(.035, .03, O.YELLOW, 14).at(w*.40, -.105, -h*.24)).join(disc(.026, .05, O.RED, 14).at(w*.40, -.105, -h*.24))


def frame(sx, sz, w=.14, mat=O.DGREY):
    """Upright square frame with corner plates, in the XZ plane, bottom on z = 0."""
    m = Mesh()
    for s in (-1, 1):
        m.join(box(s*(sx/2-w/2), 0, sz/2, w, w, sz, mat, .015)).join(box(0, 0, sz-w/2 if s > 0 else w/2, sx-2*w, w*.9, w, mat))
        for z, k in ((w, 1), (sz-w, -1)):
            m.join(P.box(.42, .05, .10, mat).turned("y", 45*s*k).at(s*(sx/2-w-.13), 0, z+k*.13))
    return m


def ring(r, w, t, mat, n=36):
    """Band of radius r round the Y axis, w wide and t thick, middle on the origin."""
    if t < .013:
        return lie(lathe([(r+t, -w/2), (r+t, w/2)], mat, n))
    return lie(lathe([(r, -w/2), (r+t, -w/2+min(t, w)*.25), (r+t, w/2-min(t, w)*.25), (r, w/2)], mat, n))


def bed_rails(sx, sy, h=.22):
    """Two yellow rails the machine slides out on, bolted to the deck."""
    m = Mesh()
    for s in (-1, 1):
        m.join(box(s*sx*.34, 0, .03, .30, sy, .06, O.YELLOW)).join(box(s*sx*.34, 0, .06+(h-.06)/2, .12, sy-.02, h-.06, O.DGREY))
        for y in np.linspace(-sy/2+.2, sy/2-.2, max(2, round(sy/1.2))):
            for e in (-.11, .11):
                m.join(cyl(.022, .03, STEEL, 6).at(s*sx*.34+e, y, .06))
    return m


def reactor(sx, sy, sz):
    """Pressure vessel lying in two frames: rod drives on its front, coolant mains along its top, bands and probes round it."""
    m, f = bed_rails(sx, sy), -sy/2
    r, c = min(sx, sz)*.37, .22+min(sx, sz)*.42
    m.join(lie(lathe([(0, 0), (r*.5, .03), (r*.82, .16), (r*.96, .36), (r, .60), (r, sy-1.5), (r*.96, sy-1.26), (r*.82, sy-1.06), (r*.5, sy-.93), (0, sy-.9)], "darkmetal", 40)).at(0, f+.45, c))
    for y in (f+1.10, -.55, .95, -f-1.12):
        m.join(ring(r+.004, .16, .07, O.ORANGE).at(0, y, c))
        for a in range(0, 360, 45):
            m.join(box(0, 0, r+.10, .10, .20, .07, STEEL).turned("y", a+22).at(0, y, c))
    for y in (f+1.35, -f-1.55):
        m.join(frame(sx, sz-.1, .20).at(0, y, .1))
        for s in (-1, 1):
            m.join(rod((s*(sx/2-.12), y, c), (s*(r-.02), y, c), .11, CAST, 14)).join(flange(.11).turned("y", -90*s).at(s*(r+.12), y, c))
    m.join(disc(r*.70, .14, CAST, 32).at(0, f+.62, c))           # head with its bolts and rod drives
    for a in np.linspace(0, 2*math.pi, 16, endpoint=False):
        m.join(disc(.045, .24, STEEL, 6).at(r*.61*math.cos(a), f+.62, c+r*.61*math.sin(a)))
    for x, z in [(0, 0)]+[(r*.34*math.cos(a), r*.34*math.sin(a)) for a in np.linspace(.3, 2*math.pi+.3, 6, endpoint=False)]:
        m.join(disc(.075, .50, "bare", 14).at(x, f+.56, c+z)).join(disc(.095, .05, CAST, 14).at(x, f+.40, c+z)).join(disc(.06, .05, O.YELLOW, 12).at(x, f+.09, c+z))
        m.join(box(x, f+.046, c+z, .03, .012, .03, "lightamber"))
        m.join(tube([(x, f+.12, c+z+.05), (x*1.3, f+.10, c+z*.5+r*.62), (x*.9, f+.35, c+r*1.02)], .013, HOSE, 5, .12))
    m.join(box(0, f+.36, c+r*1.03, r*1.2, .22, .14, O.DGREY, .01))
    for s in (-1, 1):                                            # coolant mains with branches into the vessel
        x, z = s*sx*.30, sz-.16
        m.join(rod((x, f+.7, z), (x, -f-.4, z), .13, "bare" if s < 0 else O.RED, 16)).join(cyl(.16, .06, CAST, 16).turned("x", 90).at(x, f+.70, z)).join(cyl(.16, .06, CAST, 16).turned("x", 90).at(x, -f-.36, z))
        for y in np.linspace(f+2.0, -f-2.2, 4):
            m.join(pipe([(x, y, z), (x*.92, y, c+r*.7), (s*r*.66, y, c+r*.66)], .055, "bare" if s < 0 else O.RED, 10, .1, (0, 1)))
        m.join(hatch(.9, .6, O.GREY, True, 4).turned("z", 90*s).at(s*(sx/2-.10), .15, 1.0)).join(box(s*(sx/2-.16), .15, .61, .10, 1.3, 1.20, O.DGREY))
    m.join(panel(1.1, .62, 2).at(-sx*.02, f+.02, .56)).join(box(0, f+.12, .28, 1.1, .10, .54, O.DGREY))
    return m


def long_drive(sx, sy, sz):
    """A line of heavy coils round one tube, with capacitor cases down both sides and cables thick as an arm."""
    from .outfit import words                                    # outfit needs this module first
    m, f, c, r = bed_rails(sx, sy), -sy/2, sz*.56, min(sx, sz)*.25
    m.join(lie(cyl(r, sy-1.0, "bare", 32)).at(0, f+.6, c))
    n = 7
    for i, y in enumerate(np.linspace(f+1.35, -f-.8, n)):
        t = r*(.80 if i % 2 == 0 else .62)
        m.join(ring(r+.004, .42, t, COPPER, 28).at(0, y, c))
        for e in (-.25, .25):
            m.join(ring(r+t+.012, .06, .012, O.DGREY).at(0, y+e, c))
        for a in (45, 135, 225, 315):
            m.join(box(0, 0, r+t+.035, .16, .62, .07, O.DGREY).turned("y", a).at(0, y, c))
        m.join(box(0, y, .22+(c-r-t-.22)/2, .5, .30, max(.1, c-r-t-.18), O.DGREY))
    for x, z in ((-1.92*r, 0), (1.92*r, 0), (0, 1.92*r)):        # tie bars
        m.join(rod((x, f+.8, c+z), (x, -f-.3, c+z), .035, STEEL, 8))
    m.join(lie(lathe([(r*.35, 0), (r*.45, .02), (r*1.15, .30), (r*1.5, .34), (r*1.5, .46), (r, .50)], CAST, 32)).at(0, f+.14, c))
    m.join(disc(r*.33, .05, "lightgreen", 20).at(0, f+.22, c)).join(lathe([(r*.33, 0), (r*.44, 0), (r*.44, .05), (r*.33, .05)], STEEL, 20).turned("x", 90).at(0, f+.20, c))
    for a in np.linspace(0, 2*math.pi, 12, endpoint=False):
        m.join(disc(.03, .05, STEEL, 6).at(r*1.36*math.cos(a), f+.485, c+r*1.36*math.sin(a)))
    k = 6
    for s in (-1, 1):
        x = s*(sx/2-.22)
        m.join(box(x, .1, .40, .44, sy-1.5, .16, O.DGREY))
        for i, y in enumerate(np.linspace(f+1.25, -f-1.05, k)):
            m.join(box(x, y, .86, .40, .84, .76, O.GREY, .02)).join(box(x+s*.203, y, .90, .012, .62, .40, O.DGREY)).join(box(x+s*.212, y+.2, 1.16, .012, .05, .05, "lightgreen" if i != 4 else "lightamber"))
            for e in (-.2, .2):
                m.join(box(x, y+e, 1.29, .10, .10, .10, COPPER)).join(cyl(.035, .06, STEEL, 6).at(x, y+e, 1.34))
            m.join(tube([(x, y-.2, 1.36), (x*.86, y-.1, 1.72), (s*(r+.3), y, c+.12)], .042, (O.RED, HOSE)[i % 2], 8, .16))
        m.join(rod((x, f+.95, 1.39), (x, -f-.75, 1.39), .02, COPPER, 6))
    m.join(panel(1.2, .56, 3).at(0, f+.02, .60)).join(box(0, f+.14, .33, 1.1, .12, .60, O.DGREY)).join(box(0, f+.35, .5, .7, .5, .55, O.DGREY, .02))
    e = -f-.4                                                    # its after end: a bolted cover, two coolant pipes and a number
    m.join(disc(r*1.12, .09, CAST, 32).at(0, e+.09, c)).join(disc(r*.50, .08, "darkmetal", 24).at(0, e+.17, c)).join(disc(r*.18, .05, O.YELLOW, 14).at(0, e+.22, c))
    for k, n, out in ((r*.94, 16, .09), (r*.36, 8, .17)):
        for a in np.linspace(0, 2*math.pi, n, endpoint=False):
            m.join(disc(.035, .045, STEEL, 6).at(k*math.cos(a), e+out+.045, c+k*math.sin(a)))
    for s, col in ((-1, "bare"), (1, O.RED)):
        x = s*r*.70
        m.join(pipe([(x, e+.09, c-r*.30), (x, e+.25, c-r*.30), (x, e+.25, .03)], .075, col, 12, .12, (1, 1)))
    m.join(box(0, e+.105, c+r*.66, .70, .03, .22, O.TAG)).join(words("DRIVE 2", .10, O.BLACK).turned("x", 90).turned("z", 180).at(0, e+.123, c+r*.66-.05))
    return m


def engines(sx, sy, sz):
    """Four turbopumps that feed the six main rockets, on one bench, with their mains going out through the aft wall (+Y)."""
    m, b = bed_rails(sx, sy, .16), sy/2
    m.join(box(0, .1, .22, sx, sy-.3, .12, "darkmetal")).join(box(0, b-.10, sz*.5, sx, .16, sz-.2, O.DGREY))
    for x in np.linspace(-sx*.5+.06, sx*.5-.06, 6):
        m.join(box(x, b-.24, sz*.5, .12, .14, sz-.2, O.RIB))
    m.join(rod((-sx/2+.1, .15, sz-.45), (sx/2-.1, .15, sz-.45), .20, "bare", 24)).join(rod((-sx/2+.1, .45, sz-.95), (sx/2-.1, .45, sz-.95), .12, O.RED, 16))
    for s in (-1, 1):
        m.join(cyl(.26, .06, CAST, 20).turned("y", 90).at(s*(sx/2-.1)-.03, .15, sz-.45)).join(cyl(.16, .05, CAST, 16).turned("y", 90).at(s*(sx/2-.1)-.025, .45, sz-.95))
    for i, x in enumerate((-3.0, -1.45, 1.45, 3.0)):
        x *= sx/8
        m.join(lathe([(.40, .28), (.40, .38), (.30, .42), (.30, .52), (.52, .66), (.52, .78), (.30, .92), (.30, 1.52), (.12, 1.62)], CAST, 24, True, True).at(x, -.25, 0))
        for q in np.linspace(0, 2*math.pi, 8, endpoint=False):
            m.join(quad(0, 0, 0, .04, .04, STEEL, -90).at(x+.36*math.cos(q), -.25+.36*math.sin(q), .392))
        for z in (1.06, 1.44):
            m.join(cyl(.35, .03, O.RIB, 20).at(x, -.25, z-.015))
        m.join(pipe([(x, -.25, 1.60), (x, -.25, sz-.45), (x, .15, sz-.45)], .10, "bare", 14, .14, (1, 0)))
        m.join(pipe([(x+.44, -.25, .72), (x+.62, -.25, .72), (x+.62, b-.14, .72)], .10, "bare", 12, .14, (1, 1)))
        m.join(pipe([(x-.20, -.05, 1.3), (x-.20, .45, 1.3), (x-.20, .45, sz-.95)], .05, O.RED, 10, .1, (1, 0)))
        m.join(gauge(.085, 35*i-40).at(x, -.53, 1.31)).join(disc(.02, .05, STEEL, 6).at(x, -.52, 1.31))
        m.join(tube([(x+.18, -.50, 1.18), (x+.40, -.62, 1.0), (x+.40, -.55, .4), (x+.3, -.4, .28)], .016, HOSE, 6, .1))
    m.join(box(0, -b+.24, .98, 1.5, .44, 1.40, O.GREY, .02)).join(panel(1.3, .66, 1).at(0, -b+.03, 1.32)).join(hatch(1.2, .5, O.GREY, True, 5).at(0, -b+.02, .62))
    for x in (-.5, 0, .5):
        m.join(rod((x, -b+.3, 1.66), (x, -b+.3, sz-.62), .03, (O.BLACK, O.YELLOW, O.RED)[int(x*2+1)], 6))
    return m


def shield(sx, sy, sz):
    """Shield generator: charge cabinets below, ribbed insulator columns above, joined by copper bars."""
    m, f = bed_rails(sx, sy), -sy/2
    h = sz*.42
    m.join(box(0, 0, .22+h/2, sx, sy, h, O.GREY, .02)).join(box(0, 0, .24+h, sx+.04, sy+.04, .05, O.DGREY))
    for x in (-sx*.31, 0, sx*.31):
        m.join(hatch(sx*.27, h*.72, O.GREY, True, 5).at(x, f, .22+h*.47)) if x else None
    m.join(panel(sx*.30, h*.62, 2).at(0, f, .22+h*.52))
    for s in (-1, 1):
        for y in np.linspace(f+.7, -f-.7, 3):
            m.join(hatch(.9, h*.7, O.GREY, True).turned("z", 90*s).at(s*sx/2, y, .22+h*.48))
    top, hi = .26+h, sz-.18-(.26+h)
    for x in (-sx*.30, 0, sx*.30):
        for y in (f+.75, -f-.75):
            p, k = [(.18, 0), (.18, .10)], 3
            for i in range(k):
                z = .10+(hi-.16)*(i+.1)/k
                p += [(.10, z), (.19, z+.07)]
            m.join(lathe(p+[(.12, hi-.05), (.12, hi)], pal("#8A6A3E", .3, .3), 18, False, True).at(x, y, top))
        m.join(box(x, 0, sz-.15, .14, sy-1.1, .05, COPPER))
        for y in (f+.75, -f-.75):
            m.join(cyl(.05, .05, STEEL, 6).at(x, y, sz-.13))
    m.join(box(0, 0, sz-.10, sx*.72, .16, .05, COPPER)).join(tube([(sx*.30, f+.75, sz-.13), (sx*.42, f+.55, sz-.3), (sx*.46, f+.45, top+.02)], .035, HOSE, 8, .15))
    return m


def cooler(sx, sy, sz):
    """Heat exchanger: a finned block between two headers, with a pump and its pipes in front."""
    m, f = bed_rails(sx, sy), -sy/2
    y0, d = .45, sy-1.1
    for s in (-1, 1):
        m.join(box(s*(sx/2-.12), y0, .22+(sz-.22)/2, .24, d, sz-.24, O.RIB, .02))
    m.join(box(0, y0, sz-.10, sx-.4, d, .2, O.RIB)).join(box(0, y0, .32, sx-.4, d, .2, O.RIB)).join(box(0, y0, sz/2+.1, sx-.5, d-.24, sz-.6, "darkmetal"))
    for x in np.linspace(-sx/2+.32, sx/2-.32, 22):
        m.join(box(x, y0-d/2+.07, sz/2+.1, .02, .13, sz-.7, COPPER))
    for z in np.linspace(.75, sz-.5, 5):
        m.join(rod((-sx/2+.24, y0-d/2-.01, z), (sx/2-.24, y0-d/2-.01, z), .028, COPPER, 8))
    for s in (-1, 1):
        for y in (y0-.7, y0+.7):
            m.join(hatch(1.1, sz*.55, O.RIB, True, 6).turned("z", 90*s).at(s*sx/2, y, sz*.52))
        x = s*(sx/2-.14)
        m.join(rod((x, f+.72, .5), (x, f+.72, sz-.3), .10, O.RED if s > 0 else "bare", 16)).join(cyl(.13, .05, CAST, 16).at(x, f+.72, sz-.32)).join(cyl(.13, .05, CAST, 16).at(x, f+.72, .48))
        for z in (.95, 1.75, 2.5):
            m.join(pipe([(x, f+.72, z), (x, y0-d/2-.0, z)], .06, "bare", 10, 0, (0, 1)))
    m.join(box(0, f+.30, .34, 1.0, .50, .24, O.DGREY, .02))       # pump and motor
    m.join(rod((-.42, f+.30, .72), (.22, f+.30, .72), .20, O.GREY, 24)).join(rod((.22, f+.30, .72), (.46, f+.30, .72), .27, CAST, 24))
    for x in np.linspace(-.36, .16, 7):
        m.join(rod((x-.01, f+.30, .72), (x+.01, f+.30, .72), .225, O.GREY, 24))
    m.join(pipe([(.34, f+.30, .95), (.34, f+.30, 1.30), (sx/2-.14, f+.30, 1.30), (sx/2-.14, f+.66, 1.30)], .07, O.RED, 12, .14, (1, 1))).join(pipe([(.48, f+.30, .72), (.80, f+.30, .72), (.80, f+.30, .06)], .07, "bare", 12, .12, (1, 1)))
    m.join(pipe([(-.45, f+.48, .62), (-sx/2+.14, f+.48, .62), (-sx/2+.14, f+.66, .62)], .07, "bare", 12, .12, (1, 1)))
    m.join(gauge(.08, 30).at(.72, f+.225, 1.42)).join(rod((.72, f+.26, 1.30), (.72, f+.26, 1.42), .012, STEEL, 6))
    return m.join(box(-.35, f+.36, 1.42, .10, .5, .10, O.DGREY)).join(panel(.80, .52, 1).at(-.35, f+.16, 1.58))


def tanks(sx, sy, sz):
    """Four long pressure tanks in a rack, with a manifold, a valve and a gauge for each at the front."""
    m, f = bed_rails(sx, sy, .16), -sy/2
    r = min(sx/4, (sz-.3)/4)*.88
    for y in np.linspace(f+1.0, -f-.5, 5):
        for x in (-sx/2+.05, 0, sx/2-.05):
            m.join(box(x, y, sz/2+.05, .10, .12, sz-.1, O.DGREY))
        for z in (.22, sz/2+.04, sz-.05):
            m.join(box(0, y, z, sx-.02, .12, .08, O.DGREY))
    for i, (a, b) in enumerate(((-1, 0), (1, 0), (-1, 1), (1, 1))):
        x, z = a*sx/4, .26+r+.03+b*(sz/2-.13)
        L = sy-1.1
        m.join(lie(lathe([(0, 0), (r*.6, .05), (r, .34), (r, L-.34), (r*.6, L-.05), (0, L)], CREAM, 28)).at(x, f+.75, z))
        for y in (f+1.6, .6, -f-1.6):
            m.join(ring(r+.002, .07, .010, (O.ORANGE, O.YELLOW)[i % 2]).at(x, y, z))
        m.join(disc(.09, .16, CAST, 14).at(x, f+.80, z)).join(flange(.07).turned("x", 90).at(x, f+.68, z))
        m.join(rod((x, f+.72, z), (x, f+.34, z), .05, "bare", 12)).join(gauge(.07, 30*i-50).at(x+a*.26, f+.40, z+.22)).join(tube([(x, f+.5, z), (x+a*.26, f+.5, z+.08), (x+a*.26, f+.40, z+.20)], .010, COPPER, 6, .04))
        m.join(wheel(.13, O.RED, .10).at(x, f+.30, z)).join(disc(.075, .10, CAST, 12).at(x, f+.38, z))
        m.join(rod((x, f+.42, z), (a*.12, f+.42, z), .045, "bare", 10))
    for a in (-1, 1):
        m.join(rod((a*.12, f+.42, .02), (a*.12, f+.42, sz-.25), .07, "bare" if a < 0 else O.RED, 14)).join(cyl(.10, .05, CAST, 14).at(a*.12, f+.42, sz-.27)).join(cyl(.12, .04, CAST, 14).at(a*.12, f+.42, 0))
    return m.join(box(0, f+.30, sz*.62, .10, .3, .08, O.DGREY)).join(panel(.70, .50, 3).at(0, f+.16, sz*.60))


def air_plant(sx, sy, sz):
    """Air plant: filter drawers in front, a blower on its back and two scrubber columns with a trunk between them."""
    m, f = bed_rails(sx, sy), -sy/2
    h = sz*.62
    m.join(box(0, .1, .22+h/2, sx, sy-.3, h, O.SAGE, .02))
    for i in range(3):
        for j in range(2):
            x, z = (i-1)*sx*.31, .22+h*(.27+.46*j)
            m.join(box(x, f+.24, z, sx*.29, .04, h*.42, O.RIB, .01)).join(pull(.26, O.YELLOW, .05).at(x, f+.22, z-h*.12))
            for k in range(4):
                m.join(box(x, f+.217, z+h*.14-k*.045, sx*.22, .012, .018, O.BLACK))
    for s in (-1, 1):
        m.join(lathe([(.34, 0), (.34, .06), (.28, .08), (.28, sz-h-.50), (.34, sz-h-.48), (.34, sz-h-.42), (.22, sz-h-.32), (.12, sz-h-.28)], CAST, 24, False, True).at(s*sx*.30, -.2, .22+h))
        m.join(pipe([(s*sx*.30, -.2, sz-.12), (s*sx*.30, .35, sz-.12), (s*.2, .55, sz-.12)], .09, "bare", 12, .12, (0, 1))).join(hatch(.9, .8, O.SAGE, True, 5).turned("z", 90*s).at(s*sx/2, .2, 1.0))
    m.join(box(0, .75, .22+h+(sz-h-.22)/2, .9, .8, sz-h-.22, O.DGREY, .02))
    for z in np.linspace(.22+h+.1, sz-.1, 4):
        m.join(box(0, .75, z, .97, .87, .04, O.RIB))
    return m.join(panel(.62, .44, 2).at(0, -.02, sz*.60+.22)).join(box(0, .10, sz*.6+.12, .5, .30, .60, O.DGREY))


def scanner(sx, sy, sz):
    """Rack of instrument drawers for the scanner."""
    m = box(0, 0, .05, sx-.04, sy-.04, .10, O.BLACK).join(box(0, .02, sz/2+.05, sx, sy-.04, sz-.1, O.DGREY, .015))
    f = -sy/2
    for i in range(3):
        x, w = (i-1)*sx/3, sx/3-.05
        z = .16
        for k, h in enumerate(((.42, .22, .22, .40, .22, .22), (.30, .30, .22, .40, .30, .16), (.22, .22, .40, .22, .40, .22))[i]):
            c = (O.GREY, O.RIB, O.BLACK)[(i*2+k) % 3]
            m.join(box(x, f-.005, z+h/2, w, .03, h-.012, c, .004))
            for s in (-1, 1):
                m.join(pull(h*.6, STEEL, .03).turned("y", 90).at(x+s*(w/2-.03), f-.02, z+h/2))
            if h > .35:
                m.join(box(x, f-.021, z+h/2, w*.62, .004, h*.66, "screen")).join(box(x-.05, f-.024, z+h*.55, w*.36, .002, .006, "lightgreen"))
            elif (i+k) % 2:
                m.join(lamps(["lightgreen", "lightamber", "lightgreen", O.RED], .06, .018).at(x, f-.02, z+h/2))
            else:
                for q in range(3):
                    m.join(disc(.022, .03, O.BLACK, 10).at(x-.1+q*.1, f-.02, z+h/2))
            z += h
    for x in (-.6, -.2, .3, .7):
        m.join(rod((x, .15, sz), (x, .15, 2.88), .022, (O.BLACK, O.RED, O.YELLOW, HOSE)[int((x+.6)*3) % 4], 6))
    return m


MACHINES = dict(reactor=reactor, long_drive=long_drive, engines=engines, shield=shield, cooler=cooler, tanks=tanks, air_plant=air_plant, scanner=scanner)


def bay(ship, kind, x, y, z, size, turn=0, reach=1.3):
    """Fit a machine where a person can reach it. turn: which way its front looks, 0 is aft."""
    ship.inside.join(MACHINES[kind](*size).moved(chain(T(x, y, z), rot("z", turn))))
    ship.solid((x, y, z+size[2]/2), size, rot("z", turn), kind="furniture")
    f = (rot("z", turn) @ np.array([0, -1, 0, 0]))[:3]
    ship.term(f"term_{kind}", tuple(np.array([x, y, z+size[2]*.6])+f*size[1]/2), kind, tuple(f), reach)


def tug():
    """Tow tractor for moving ships about the hangar, nose at +Y, 2.6 m long."""
    m = P.slab([(-.62, -1.25), (.62, -1.25), (.62, .95), (.48, 1.25), (-.48, 1.25), (-.62, .95)], .30, .72, O.YELLOW)
    m.join(box(0, .72, .80, 1.02, .82, .20, O.YELLOW, .04)).join(box(0, 0, .26, 1.0, 2.3, .10, O.DGREY)).join(box(0, -.95, .82, 1.10, .50, .22, O.YELLOW, .03))
    m.join(hatch(.8, .6, O.YELLOW, True, 5).turned("x", -90).at(0, .72, .90)).join(box(0, 1.27, .42, 1.1, .08, .24, O.BLACK, .02))
    for x in (-1, 1):
        for y in (-.80, .78):
            m.join(lathe([(.13, -.10), (.29, -.11), (.29, .11), (.13, .10)], O.BLACK, 24).turned("y", 90).at(x*.60, y, .30)).join(cyl(.18, .20, CREAM, 18).turned("y", 90).at(x*.60-.10, y, .30))
            for a in range(0, 360, 72):
                m.join(box(0, 0, .11, .22, .025, .025, STEEL).turned("x", a).at(x*.60, y, .30))
        m.join(box(x*.38, 1.26, .62, .16, .03, .12, "light")).join(box(x*.45, -1.26, .60, .12, .02, .06, "lightred"))
        m.join(tube([(x*.56, -1.12, .92), (x*.56, -1.12, 1.62), (x*.56, -.72, 1.62), (x*.56, -.66, .72)], .022, O.BLACK, 8, .10))
    m.join(rod((-.56, -.95, 1.62), (.56, -.95, 1.62), .02, O.BLACK, 8)).join(cyl(.05, .09, "lightamber", 14).at(0, -.95, 1.64))
    m.join(box(0, -.42, .75, .44, .40, .10, O.DGREY)).join(box(0, -.70, 1.0, .24, .08, .34, O.DGREY)).join(F.pad(.48, .44, .10, O.SEAT, .035, .01, 0, 1, 2).at(0, -.42, .79)).join(F.pad(.46, .09, .40, O.SEAT, .035, 0, 0, 1, 2).turned("x", 8).at(0, -.66, 1.06))
    w = tube([(.17*math.cos(t), .17*math.sin(t), 0) for t in np.linspace(0, 2*math.pi, 19)], .012, O.BLACK, 8).join(rod((-.17, 0, 0), (.17, 0, 0), .009, STEEL, 6)).join(rod((0, 0, 0), (0, 0, -.42), .018, STEEL, 8))
    m.join(w.turned("x", 28).at(0, .04, 1.10)).join(box(0, .26, .92, .7, .10, .22, O.DGREY, .02)).join(gauge(.05, 20).at(-.16, .21, .95)).join(gauge(.05, -40).at(.16, .21, .95))
    return m.join(box(0, -1.32, .40, .16, .16, .05, STEEL)).join(cyl(.025, .16, STEEL, 10).at(0, -1.36, .36))


def ground_power():
    """Wheeled power unit for ships on the deck, 1.6 x 0.9, with its cable coiled on the end."""
    m = box(0, 0, .72, 1.5, .86, .90, O.SAGE, .03).join(box(0, 0, .22, 1.56, .80, .10, O.DGREY))
    m.join(panel(.7, .44, 2).at(-.32, -.43, .86)).join(hatch(.52, .62, O.SAGE, True, 6).at(.42, -.43, .78)).join(hatch(1.2, .62, O.SAGE, True, 6).turned("z", 180).at(0, .43, .76))
    for x in (-.55, .55):
        for y in (-.34, .34):
            m.join(cyl(.14, .09, O.BLACK, 20).turned("x", 90).at(x, y+.045, .14)).join(cyl(.06, .10, STEEL, 12).turned("x", 90).at(x, y+.05, .14))
    for k in range(4):
        m.join(P.tube([(.20*math.cos(t), .20*math.sin(t), 0) for t in np.linspace(0, 2*math.pi, 17)], .028, HOSE, 5).turned("y", 90).at(.79+k*.052, 0, .80))
    m.join(box(.86, 0, .97, .24, .12, .05, STEEL)).join(rod((-.5, .1, 1.17), (-.5, .1, 1.34), .05, "darkmetal", 12))
    return m.join(tube([(-.76, -.30, .70), (-1.0, -.30, 1.0), (-1.0, .30, 1.0), (-.76, .30, .70)], .018, O.BLACK, 8, .05))


def broom():
    """Who sweeps a wreck?"""
    m = rod((0, 0, .15), (.20, .02, 1.46), .013, "wood", 10).join(box(0, 0, .135, .30, .055, .045, "wood", .012))
    n = 15
    for i in range(n):
        x = -.135+.27*i/(n-1)
        for y in (-.014, .014):
            m.join(P.box(.015, .020, .118, (WORN, pal("#8A7440", .95))[(i+(y > 0)) % 2]).turned("y", -x*60).at(x*1.06, y, .058))
    return m


def book(w=.24, d=.32, h=.035, cover=pal("#5B2A22", .7)):
    """Shut book lying flat, spine at -X, with a ribbon."""
    m = box(0, 0, .002, w, d, .004, cover).join(box(0, 0, h-.002, w, d, .004, cover)).join(box(.004, 0, h/2, w-.016, d-.014, h-.008, FACE))
    m.join(tube([(-w/2+.001, -d/2, h/2), (-w/2+.001, d/2, h/2)], h/2, cover, 10))
    return m.join(box(.03, -d/2-.025, h*.55, .012, .06, .002, O.RED))


def desk_lamp():
    m = lathe([(.085, 0), (.085, .012), (.03, .025), (0, .026)], O.DGREY, 24)
    m.join(tube([(0, 0, .02), (.02, .02, .22), (-.06, -.06, .40)], .008, STEEL, 8, .02)).join(cyl(.013, .03, STEEL, 10).turned("x", 90).at(.02, .035, .22))
    s = lathe([(.085, 0), (.075, .05), (.035, .10), (.02, .12), (0, .12)], O.SAGE, 24).join(lathe([(.082, .002), (.072, .05), (0, .09)], "light", 20).flipped()).join(lathe([(.026, -.0), (.030, .02), (.02, .05), (0, .055)][::-1], "lightwarm", 12))
    return m.join(s.turned("x", -20).at(-.08, -.08, .32))


def fuses(ship, name, x, y, z, side):
    """Eight glass fuses in a case on a side wall, its back on the wall. side: +1 on the starboard wall."""
    m = box(0, .035, 0, .66, .03, .60, "darkmetal").join(box(0, -.02, .31, .70, .14, .03, O.RIB)).join(box(0, -.02, -.31, .70, .14, .03, O.RIB))
    for s in (-1, 1):
        m.join(box(s*.34, -.02, 0, .03, .14, .60, O.RIB))
    for i in range(4):
        for j in range(2):
            c = (-.225+i*.15, -.03, -.13+j*.27)
            m.join(P.cyl(.019, .15, "lightamber", 7).at(c[0], c[1], c[2]-.075))
            for e in (-.085, .075):
                m.join(P.cyl(.028, .03, COPPER, 7).at(c[0], c[1], c[2]+e-.01)).join(box(c[0], .0, c[2]+e+.005, .03, .05, .025, STEEL))
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", -90*side))))
    ship.term(name, (x-side*.1, y, z), "fuses", (-side, 0, 0))


def square_lamp(ship, name, x, y, z, energy=1.0, reach=6.0):
    """Ceiling lamp: a dark case with a bright glass in it."""
    ship.inside.join(box(x, y, z-.03, .42, .56, .06, O.BLACK)).join(quad(0, 0, 0, .33, .47, "light", 90).at(x, y, z-.064))
    ship.lamp(name, (x, y, z-.2), "#F4F6FF", energy, reach)


def screen_mount(d=.12, w=.24):
    """Bracket behind a screen on a wall."""
    return box(0, -d/2, 0, w, d, .16, O.DGREY, .01).join(box(0, -.008, 0, w+.1, .016, .26, STEEL))
