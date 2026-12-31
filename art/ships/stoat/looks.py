"""Ostrell's colours and the small fittings its machines and furniture share.
Everything flat faces +Z with its back on z = 0. `front` stands such a thing on a wall that looks along -Y."""
import functools
import math
import os
import bpy
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.fittings import collar as kit_collar, flange as kit_flange
from shipkit.mats import STEEL, pal
from shipkit.parts import FONTS, bolts as kit_bolts, letters as kit_letters

LIGHT, MID, BELLY = "#8C8E90", "#6F7274", "#2F3133"
GREY, DGREY, DARK = pal(LIGHT, .52, .2), pal(MID, .55, .2), pal(BELLY, .7, .1)
RIB, SAGE, SEAT = pal("#8B8F8D", .55, .15), pal("#838D82", .55, .1), pal("#33363A", .85)
ORANGE, YELLOW, RED = pal("#C2622D", .5), pal("#B8923A", .5), pal("#9A2F22", .5)
TAG, WEB, BRONZE = pal("#D9D4C6", .8), pal("#B7AD92", .9), pal("#8A6A3E", .35, .9)
BLACK = pal("#17191A", .6, .1)
COPPER, CERAMIC, INK = pal("#9C5C38", .38, .85), pal("#C9C2B0", .35), pal("#232526", .6)


LEAN = [1.0]                                                  # wider apart bolts and clamps for a ship full of rooms


def lean():
    return LEAN[0] > 1


@functools.cache
def _outlines(text, font):
    c = bpy.data.curves.new("label", "FONT")
    c.body, c.font, c.resolution_u, c.fill_mode = text, bpy.data.fonts.load(os.path.join(FONTS, font), check_existing=True), 1, "FRONT"
    o = bpy.data.objects.new("label", c)
    me = o.to_mesh()
    v = np.array([q.co[:2] for q in me.vertices])
    f = [tuple(p.vertices) for p in me.polygons]
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    lo, hi = v.min(0), v.max(0)
    return (v-(lo+hi)/2)/(hi[1]-lo[1]), f


def letters(text, high, mat, font="Barlow-Bold.ttf"):
    """Lettering as real shapes. Small labels on a lean ship have their curves drawn with fewer points."""
    if not lean() or high > .04:
        return kit_letters(text, high, mat, font)
    v, f = _outlines(text, font)
    p = v*high
    area = lambda t: np.linalg.det([p[t[1]]-p[t[0]], p[t[2]]-p[t[0]]])
    return Mesh().add([(x, y, 0) for x, y in p], [t if area(t) > 0 else t[::-1] for t in f], mat)


def bolts(points, r=.012, h=.008, mat=STEEL, washer=True):
    return kit_bolts(points, r, h, mat, washer and not lean())


def collar(r, mat=STEEL, wide=None):
    if not lean():
        return kit_collar(r, mat, wide)
    w = wide or r
    return P.lathe([(r+w, 0), (r+w, .012), (r, .022)], mat, 14)


def flange(r, *a, **k):
    return kit_flange(r, *a, **k) if not lean() else collar(r, STEEL, r*1.3)


def handle(length=.25, mat=YELLOW, r=.014, stand=.05):
    """Grab handle along X, standing out along +Z from z = 0."""
    if not lean():
        return P.handle(length, mat, r, stand)
    m = P.tube([(-length/2, 0, 0), (-length/2, 0, stand), (length/2, 0, stand), (length/2, 0, 0)], r, mat, 10, r*1.8)
    for e in (-1, 1):
        m.join(P.lathe([(r*2.2, 0), (r*2.2, .005), (r, .007)], STEEL, 12).at(e*length/2, 0, 0))
    return m


def front(m, x=0, y=0, z=0):
    return m.turned("x", 90).at(x, y, z)


def aim(m, at, way):
    """Stand a +Z fitting at `at`, looking along `way`."""
    return m.moved(P.between(at, np.add(at, way)))


def torus(R, r, mat, n=28, k=8):
    if lean():
        n, k = min(n, 24), 6
    return P.lathe([(R+r*math.cos(t), r*math.sin(t)) for t in np.linspace(0, 2*math.pi, k+1)], mat, n)


def words(text, high=.03, mat=TAG, ink=INK, screws=True):
    """Label plate with raised lettering, screwed on."""
    m = letters(text, high, ink)
    a, b = m.bounds()
    w = b[0]-a[0]+high*(2.4 if screws else 1.0)
    out = P.box(w, high*1.9, .003, mat, .001, (0, 0, .0015)).join(m.at(0, 0, .0042))
    if fine() and screws and not (lean() and high < .035):
        for s in (-1, 1):
            out.join(P.cyl(high*.18, .003, STEEL, 6).at(s*(w/2-high*.42), 0, .003))
    return out


def gauge(r=.05, value=.6):
    """Dial with a needle."""
    m = P.lathe([(r*1.18, 0), (r*1.18, .018), (r*1.06, .026), (r*.98, .026), (r*.96, .014)], BLACK, 24)
    m.join(P.lathe([(r*.97, .012), (0, .012)], TAG, 24))
    if fine():
        for k in range(9):
            a = math.radians(225-270*k/8)
            m.join(P.box(r*.20, r*.05, .001, RED if k > 6 else INK, 0, (r*.78, 0, .0135)).turned("z", math.degrees(a)))
        m.join(P.box(r*.80, r*.07, .002, RED, 0, (r*.28, 0, .018)).turned("z", 225-270*value)).join(P.cyl(r*.12, .012, STEEL, 10).at(z=.012))
    return m


def lamp(mat, r=.011):
    """Small round indicator in its bezel."""
    return P.lathe([(r*1.5, 0), (r*1.5, .005), (r*1.05, .007)], STEEL, 12).join(P.lathe([(r*1.05, .004), (r*.9, .010), (0, .013)], mat, 12))


def toggle(up=True):
    m = P.cyl(.012, .006, STEEL, 6)
    return m.join(P.rod((0, 0, .004), (0, .014 if up else -.014, .034), .004, STEEL, 8)) if fine() else m


def knob(r=.016, turn=30):
    m = P.lathe([(r*1.25, 0), (r*1.2, .004), (r, .006), (r*.92, .024), (0, .025)], BLACK, 16)
    return m.join(P.box(r*.16, r*.95, .002, TAG, 0, (0, r*.45, .026)).turned("z", turn))


def valve(r=.09, stem=.10, mat=RED):
    """Hand wheel on its stem."""
    m = collar(r*.16, STEEL, r*.22).join(P.cyl(r*.13, stem, STEEL, 12)).join(torus(r, r*.13, mat).at(z=stem))
    for k in range(5):
        a = 2*math.pi*k/5
        m.join(P.rod((0, 0, stem), (r*math.cos(a), r*math.sin(a), stem), r*.075, mat, 8))
    return m.join(P.cyl(r*.24, r*.22, mat, 16, bevel=.004).at(z=stem-r*.10))


def pipe(points, r, mat, corner=None, ends=(True, True), n=12):
    """Pipe with a bolted collar where it starts and ends."""
    p = [np.asarray(q, float) for q in points]
    m = P.tube(p, r, mat, n, r*2.6 if corner is None else corner)
    for on, a, b in ((ends[0], p[0], p[1]), (ends[1], p[-1], p[-2])):
        if on:
            m.join(aim(collar(r*1.02, STEEL, max(.012, r*.6)), a, b-a))
    return m


def bolted(sx, sy, mat, thick=.012, every=.22, head=.008):
    """Flat cover plate with bolts round its edge."""
    m = P.box(sx, sy, thick, mat, .004, (0, 0, thick/2))
    if fine():
        every = every*LEAN[0]
        nx, ny = max(2, round(sx/every)+1), max(2, round(sy/every)+1)
        e = min(.03, sx*.15, sy*.15)
        X, Y = np.linspace(-sx/2+e, sx/2-e, nx), np.linspace(-sy/2+e, sy/2-e, ny)
        for x, y in {(round(float(x), 4), round(float(y), 4)) for x in X for y in (Y[0], Y[-1])} | {(round(float(x), 4), round(float(y), 4)) for y in Y for x in (X[0], X[-1])}:
            m.join(P.lathe([(head, 0), (head*.92, head*.7)], STEEL, 6, cap1=True, smooth=False).at(x, y, thick))
    return m


def louvre(w, h, n=5, frame=DGREY, inner=BLACK):
    """Vent with slanted slats in a frame."""
    b = min(.03, h*.12)
    m = P.box(w, h, .007, inner, 0, (0, 0, .0035)).join(P.ring(P.rounded(w, h, .008, 1), P.rounded(w-2*b, h-2*b, .004, 1), 0, .02, frame))
    p = (h-2*b)/n
    for k in range(n if fine() else 0):
        m.join(P.box(w-2*b, p*.95, .004, frame).turned("x", 35).at(0, -h/2+b+p*(k+.5), .012))
    return m


def controls(name, w=.36, h=.24, value=.55, colors=("lightgreen", "lightgreen", "lightamber")):
    """Instrument box: name, two dials, a row of lamps, switches. Its back is on z = 0."""
    k = h/.24
    m = P.box(w, h, .06, BLACK, .010, (0, 0, .03))
    m.join(P.box(w-.03, h-.03, .004, DGREY, .002, (0, 0, .061)))
    if not fine():
        return m
    z = .063
    plate = P.box(w-.06, h-.06, .004, DGREY, 0, (0, 0, .002)) if lean() else bolted(w-.06, h-.06, DGREY, .004, .5, .006)
    m.join(plate.turned("y", 180))                             # the back shows on a box that stands on a post
    high = min(.030*k, (w-.09)/max(3, len(name))*1.35)
    m.join(words(name, high).at(0, h/2-.045*k, z))
    r = min(.036*k, w*.11)
    for i, v in ((-1, value), (0, value*.7)):
        m.join(gauge(r, v).at(-w*.21+(i+1)*r*2.7-.01, -h*.06, z))
    for i, c in enumerate(colors):
        m.join(lamp(c, .010*k).at(w*.33, h*.10-i*.034*k, z))
    for i in range(max(3, int((w-.08)/.05))):
        m.join(toggle(i % 3 != 1).at(-w/2+.05+i*.05, -h/2+.045*k, z))
    return m


def switches(w, d, seed=5):
    """Panel of real switches: lit buttons, toggles, knobs and name strips in groups."""
    m = P.box(w, d, .024, BLACK, .005, (0, 0, .012))
    if not fine():
        return m
    rng = np.random.default_rng(seed)
    z, cols = .024, max(1, int((w-.03)/(.12 if not lean() else .15)))
    cw = (w-.03)/cols
    rows = max(1, int((d-.02)/(.085 if not lean() else .125)))
    ch = (d-.02)/rows
    for i in range(cols):
        for j in range(rows):
            x, y = -w/2+.015+cw*(i+.5), -d/2+.01+ch*(j+.5)
            m.join(P.box(cw-.008, ch-.008, .007, DGREY, 0, (x, y, z-.0015)))
            m.join(P.box(cw*.5, .007, .001, TAG, 0, (x, y+ch*.38, z+.0026)))
            kind = int(rng.integers(3))
            for k in range(3):
                q = (x+(k-1)*cw*.29, y-ch*.06, z+.002)
                if kind == 0:
                    c = ("lightgreen", RED, TAG, "lightamber")[int(rng.choice(4, p=(.25, .2, .4, .15)))]
                    m.join(P.box(.024, .024, .004, STEEL, .001, (q[0], q[1], q[2]+.002))).join(P.box(.019, .019, .008, c, .003, (q[0], q[1], q[2]+.007)))
                elif kind == 1:
                    m.join(toggle(bool(rng.random() < .6)).at(*q))
                elif k != 1:
                    m.join(knob(.014, float(rng.uniform(-120, 120))).at(*q))
    return m


def clamp_on(r, stand, way="z"):
    """Saddle for a pipe that runs along Y below a ceiling; the ceiling is `stand` above the pipe's middle."""
    from shipkit.fittings import clamp
    if lean():
        m = P.box(r*2+.05, .03, .006, STEEL, 0, (0, 0, stand-.003)).join(P.box(r*1.2, .024, max(.004, stand-r), STEEL, 0, (0, 0, (stand+r)/2)))
        return m.join(P.lathe([(r+.001, -.013), (r+.005, -.013), (r+.005, .013), (r+.001, .013)], STEEL, 12).turned("x", 90))
    return clamp(r, stand).turned("z", 90).turned("y", 180)


def bottle_bracket(back=.0):
    """Fire bottle in its bracket, back on y = 0 towards +Y. back: how far behind that the wall is."""
    m = P.box(.12, .012, .46, STEEL, .003, (0, -.006, .26)).join(P.box(.17, .19, .012, STEEL, .003, (0, -.095, .012)))
    for z in (.12, .36):
        m.join(torus(.083, .006, BLACK, 24, 6).moved(chain(T(0, -.095, z), np.diag([1, 1, 3, 1]))))
        m.join(P.box(.05, .02, .03, STEEL, .004, (0, -.186, z)))
    if back > .01:
        for z in (.08, .44):
            m.join(P.box(.05, back, .03, STEEL, .004, (0, back/2, z)))
    return m.join(P.extinguisher().at(0, -.095, .018))
