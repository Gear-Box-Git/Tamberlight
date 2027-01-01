"""The eight ship parts as Ostrell builds them: each works in the open inside a bolted cage that slides out on rails.
Every machine stands on the origin, front towards -Y, inside the box sx by sy by sz."""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.mats import STEEL
from shipkit.parts import bolts, round_about
from .looks import *
from .looks import front

NAMES = {"reactor": "REACTOR", "cooler": "COOLER", "shield": "SHIELD", "long_drive": "LONG DRIVE",
         "air_plant": "AIR PLANT", "scanner": "SCANNER", "engines": "ROCKET PUMPS", "tanks": "FUEL"}
LAYDOWN = rot("x", -90)                                       # +Z becomes +Y


def bar_size(sx, sy, sz):
    return float(np.clip(min(sx, sz)*.06, .035, .12))


def skid(sx, sy):
    """Two rails with stops and locking pins."""
    m = Mesh()
    for e in (-1, 1):
        x = e*sx*.36
        m.join(P.box(.07, sy, .012, YELLOW, .003, (x, 0, .006))).join(P.box(.035, sy, .045, YELLOW, .005, (x, 0, .030)))
        if fine():
            for y in (-sy/2+.05, sy/2-.05):
                m.join(P.cyl(.012, .03, STEEL, 12).at(x-e*.052, y, 0))
                if not lean():
                    m.join(torus(.014, .003, RED, 14, 6).turned("x", 90).at(x-e*.052, y, .040))
            m.join(bolts([(x+e*.027, y, .012) for y in np.linspace(-sy/2+.1, sy/2-.1, max(2, round(sy/.4)))], .007, .006))
    return m


def cage(sx, sy, sz, mat=DGREY, t=None):
    """Bolted frame round a machine: four posts, bars at top and bottom, corner plates."""
    t = t or bar_size(sx, sy, sz)
    m, z0 = Mesh(), .05
    X, Y = sx/2-t/2, sy/2-t/2
    for x in (-X, X):
        for y in (-Y, Y):
            m.join(P.box(t, t, sz-z0, mat, .005, (x, y, (sz+z0)/2)))
        for z in (z0+t/2, sz-t/2):
            m.join(P.box(t*.9, sy-2*t, t*.9, mat, .005, (x, 0, z)))
    for y in (-Y, Y):
        for z in (z0+t/2, sz-t/2):
            m.join(P.box(sx-2*t, t*.9, t*.9, mat, .005, (0, y, z)))
    if fine():
        g = t*2.4
        for x in (-1, 1):
            for z, up in ((z0+t, 1), (sz-t, -1)):
                tri = [(0, 0), (g, 0), (0, g)]
                p = P.slab(tri if up > 0 else [(0, 0), (0, -g), (g, 0)], 0, .0075, mat)
                p.join(bolts([(g*.32, g*.32*up, .0075)], .007, .006))
                p = p if x < 0 else p.mirrored()
                m.join(front(p, x*(sx/2-t*.9), -sy/2+.002, z))
    return m


def panel(m, kind, sx, sy, sz, t, w=None, h=None, value=.55, colors=("lightgreen", "lightgreen", "lightamber")):
    """Hang the instrument box in the top of the front frame, at a height a person can read."""
    w = min(w or .40, sx-2*t-.02)
    h = h or min(.26, max(.17, sz*.24))
    z = min(sz-t-h/2-.005, 1.50)
    if z < sz-t-h/2-.02:                                       # big machine: a bar of its own to hang on
        m.join(P.box(sx-2*t, t*.8, t*.8, DGREY, .005, (0, -sy/2+t/2, z+h/2+t*.4)))
    m.join(front(controls(NAMES[kind], w, h, value, colors), 0, -sy/2+.045, z))
    for e in (-1, 1):
        m.join(P.box(.03, .05, h*.6, STEEL, .003, (e*(w/2-.03), -sy/2+.068, z+h*.25)))
    return z-h/2


def vessel(r, ln, mat, n=40, neck=.45):
    """Round-ended tank along +Z from 0 to ln."""
    d = min(r*.42, ln*.3)
    a = [(0, 0), (r*neck, 0), (r*.80, d*.24), (r*.95, d*.60), (r, d), (r, ln-d), (r*.95, ln-d*.6), (r*.80, ln-d*.24), (r*neck, ln), (0, ln)]
    return P.lathe(a, mat, n)


def cradle(r, zc, w, depth=.06, mat=DGREY):
    """Saddle under a lying tank of radius r whose middle is at zc."""
    a = np.radians(np.linspace(-150, -30, 13 if fine() else 5))
    arc = [(r*1.01*math.cos(t), zc+r*1.01*math.sin(t)) for t in a]
    m, z0 = Mesh(), .055
    for (x0, a0), (x1, a1) in zip(arc, arc[1:]):
        v = [(x0, -depth/2, z0), (x1, -depth/2, z0), (x1, -depth/2, a1), (x0, -depth/2, a0)]
        v += [(x, depth/2, z) for x, _, z in v]
        m.add(v, [(0, 1, 2, 3), (5, 4, 7, 6), (3, 2, 6, 7)], mat)
    for (x, z), s in ((arc[0], 0), (arc[-1], 1)):
        v = [(x, -depth/2, z0), (x, depth/2, z0), (x, depth/2, z), (x, -depth/2, z)]
        m.add(v, [(0, 1, 2, 3)[::1 if s else -1]], mat)
    return m.join(P.box(w, depth*1.6, .03, mat, .004, (0, 0, z0+.012)))


def coil(r, w, thick, mat):
    """Wound ring round an axis along Z, middle at 0."""
    e = min(w, thick)*.25
    if lean():
        return P.lathe([(r, -w/2), (r+thick, -w/2), (r+thick, w/2), (r, w/2)], mat, 28)
    return P.lathe([(r, -w/2), (r+thick-e, -w/2), (r+thick, -w/2+e), (r+thick, w/2-e), (r+thick-e, w/2), (r, w/2)], mat, 40)


def reactor(sx, sy, sz):
    t = bar_size(sx, sy, sz)
    m = cage(sx, sy, sz)
    r = min(sx/2-t*1.6, (sz-.05-t*2)/2)*.80
    zc, y0, ln = .05+t+r*1.12, -sy/2+max(.13, sy*.09), sy-max(.13, sy*.09)-t-.03
    lay = chain(T(0, y0, zc), LAYDOWN)
    m.join(vessel(r, ln, "bare", 44), lay)
    n = int(np.clip(round(ln/(r*.62)), 3, 6))
    ys = np.linspace(r*.62, ln-r*.45, n)
    for k, z in enumerate(ys):                                 # magnets, each with its clamp and cable box
        m.join(coil(r*1.0, r*.24, r*.13, ORANGE), lay @ T(0, 0, z))
        if detail() < 2:
            m.join(coil(r*1.0, r*.07, r*.155, STEEL), lay @ T(0, 0, z))
        if fine():
            y = y0+z
            m.join(P.box(r*.34, r*.26, r*.16, BLACK, .006, (0, y, zc+r*1.19)))
            m.join(bolts([(s*r*.12, y, zc+r*1.27) for s in (-1, 1)], .006, .005))
            if k:
                for s in (-1, 1):
                    yb = y0+ys[k-1]
                    m.join(P.tube([(s*r*.10, yb+r*.12, zc+r*1.21), (s*r*.10, (y+yb)/2, zc+r*1.15), (s*r*.10, y-r*.12, zc+r*1.21)], r*.035, RED if s > 0 else BLACK, 8, r*.1))
    for y in (y0+ln*.22, y0+ln*.80):
        m.join(cradle(r*1.0, zc, sx-2*t).at(0, y, 0))
    # front hatch with a thick window on the plasma
    f = min(.62*r, r*.62)
    h = P.lathe([(f, -.03), (f*1.28, -.03), (f*1.28, .02), (f*1.20, .028), (f*.62, .028), (f*.56, .052), (f*.42, .052), (f*.36, .02)], STEEL, 36)
    h.join(P.lathe([(f*.37, .022), (0, .026)], "lightamber", 28))
    if fine():
        h.join(bolts(round_about(f*1.05, 12, .028), max(.007, f*.05), .010))
        h.join(P.box(f*.12, f*.76, .008, STEEL, .002, (0, 0, .030))).join(P.box(f*.76, f*.12, .008, STEEL, .002, (0, 0, .030)))
    m.join(front(h, 0, y0, zc))
    # coolant in and out: off the shoulder, down the side, through the floor
    pr = max(.018, r*.075)
    for s in (-1, 1):
        for y, mat in ((y0+(ys[0]+ys[1])/2, STEEL), (y0+(ys[-1]+ys[-2])/2, SAGE)):
            c = .5
            m.join(pipe([(s*r*c, y, zc+r*.86), (s*r*.72, y, zc+r*1.16), (s*(r*1.0+pr*1.2+.012), y, zc+r*.95), (s*(r*1.0+pr*1.2+.012), y, .012)], pr, mat, r*.25))
    low = panel(m, "reactor", sx, sy, sz, t, value=.7, colors=("lightgreen", "lightgreen", "lightamber"))
    if fine():
        m.join(P.tube([(sx*.18, -sy/2+.07, low+.02), (sx*.26, -sy/2+.10, low-.05), (sx*.30, y0+r*.5, zc+r*.62)], .009, BLACK, 8, .05))
        m.join(front(words("HOT", .035, YELLOW), 0, -sy/2-.001, .05+t*.5+.01)) if t > .05 else None
    return m


def long_drive(sx, sy, sz):
    t = bar_size(sx, sy, sz)
    m = cage(sx, sy, sz)
    r = min(sx/2-t*2, (sz-.05-t*2)/2)*.62
    zc, a = .05+t+r*1.75, max(.14, sy*.07)
    ln = sy-2*a
    lay = chain(T(0, -sy/2+a, zc), LAYDOWN)
    m.join(P.lathe([(0, 0), (r*.30, 0), (r*.34, ln*.02), (r*.60, ln*.08), (r*.60, ln*.92), (r*.34, ln*.98), (r*.30, ln), (0, ln)], "bare", 32), lay)
    n = int(np.clip(ln/(r*.40), 6, 10)) if fine() else 5
    for k, z in enumerate(np.linspace(ln*.12, ln*.88, n)):     # stacked windings between ceramic plates
        m.join(coil(r*.58, ln*.76/n*.62, r*.42, COPPER), lay @ T(0, 0, z))
    for z in np.linspace(ln*.12-ln*.38/n, ln*.88+ln*.38/n, n+1):
        m.join(coil(r*.58, ln*.012, r*.58, CERAMIC), lay @ T(0, 0, z))
    for s in (-1, 1):
        for y in np.linspace(-sy/2+a+ln*.1, sy/2-a-ln*.1, 3):
            m.join(P.box(r*.16, r*.30, zc-.05, DGREY, .005, (s*r*1.05, y, (zc+.05)/2)))
        m.join(P.rod((s*r*1.05, -sy/2+a+ln*.06, zc), (s*r*1.05, sy/2-a-ln*.06, zc), r*.07, STEEL, 12))
        # bus bar on insulators over the top
        x = s*r*.42
        zb = zc+r*1.36
        m.join(P.box(r*.20, ln*.86, r*.07, COPPER, .003, (x, 0, zb)))
        if fine():
            for y in np.linspace(-ln*.36, ln*.36, 4):
                m.join(P.lathe([(r*.10, 0), (r*.16, r*.05), (r*.09, r*.10), (r*.16, r*.15), (r*.09, r*.20)], CERAMIC, 16).at(x, y, zc+r*1.13)).join(P.cyl(r*.05, .008, STEEL, 6).at(x, y, zb+r*.035))
            q = max(.02, r*.09)
            m.join(pipe([(x, ln*.43, zb), (x, sy/2-a*.55, zb-.01), (x, sy/2-a*.55, .012)], q, RED if s > 0 else BLACK, .06, (False, True)))
    if fine():                                                 # row of capacitors down each side
        cr = max(.028, min(.06, sx*.05))
        k = int(np.clip(ln*.8/(cr*2.5), 4, 10))
        for s in (-1, 1):
            x = s*(sx/2-t-cr*1.1)
            m.join(P.box(cr*2.2, ln*.86, .02, STEEL, .003, (x, 0, .065+t*.4)))
            for y in np.linspace(-ln*.38, ln*.38, k):
                m.join(P.cyl(cr, cr*4.2, SAGE, 20, bevel=0 if lean() else .006).at(x, y, .075+t*.4)).join(P.cyl(cr*.25, cr*.5, BRONZE, 10).at(x, y, .075+t*.4+cr*4.2))
    # front end: ring of field pins round the core
    e = P.lathe([(r*.36, .01), (r*.80, .01), (r*.80, .045), (r*.70, .055), (r*.36, .055)], STEEL, 32)
    e.join(P.lathe([(r*.34, .04), (0, .05)], "lightgreen", 24))
    if fine():
        e.join(bolts(round_about(r*.60, 8, .055), max(.007, r*.05), .012))
    m.join(front(e, 0, -sy/2+a+.03, zc))
    panel(m, "long_drive", sx, sy, sz, t, value=.35)
    return m


def tanks(sx, sy, sz, hang=0.0):
    """Pairs of fuel bottles strapped in a frame, all fed to one manifold. hang: distance up to the ceiling."""
    t = bar_size(sx, sy, sz)*.8
    m = cage(sx, sy, sz, t=t) if not hang else Mesh()
    base = .05 if not hang else 0
    room = sz-base-2*t
    rows = max(1, int(room/(sx/2)+.35))
    r = min((sx-2*t)/4, room/rows/2)*.90
    front_gap = max(.13, r*.55)
    ln = sy-front_gap-t-.03
    y0 = -sy/2+front_gap
    zs = [base+t+room*(i+.5)/rows for i in range(rows)]
    for z in zs:
        for s in (-1, 1):
            x = s*(sx/4-t*.4)
            m.join(vessel(r, ln, RIB, 32, .30), chain(T(x, y0, z), LAYDOWN))
            for y in (y0+ln*.24, y0+ln*.76):
                m.join(coil(r, .045, .006, YELLOW), chain(T(x, y, z), LAYDOWN))
            # neck, valve, and the branch to the manifold
            m.join(P.rod((x, y0-front_gap*.45, z), (x, y0+.01, z), r*.20, STEEL, 16))
            m.join(front(valve(min(.07, r*.42), .05, RED), x, y0-front_gap*.42, z))
            m.join(P.rod((x, y0-front_gap*.25, z), (0, y0-front_gap*.25, z), max(.012, r*.09), COPPER, 12))
    for y in (y0+ln*.24, y0+ln*.76):
        for z in zs if rows > 1 or not hang else ():
            m.join(P.box(sx-2*t, .05, .02, DGREY, .003, (0, y, z-r-.012)))
    mr = max(.016, r*.12)
    if hang:
        for y in (y0+ln*.24, y0+ln*.76):
            m.join(P.box(sx, .05, .03, DGREY, .004, (0, y, zs[0]-r-.02)))
            for s in (-1, 1):
                x = s*(sx/2-.012)
                m.join(P.box(.024, .05, sz+hang-zs[0]+r+.02, DGREY, .004, (x, y, (sz+hang+zs[0]-r-.02)/2)))
                m.join(P.box(.07, .10, .012, STEEL, .002, (x, y, sz+hang-.007)))
        m.join(pipe([(0, y0-front_gap*.25, zs[0]), (0, y0-front_gap*.25, sz+hang-.003)], mr, COPPER, ends=(False, True)))
        m.join(front(words(NAMES["tanks"], .045), 0, y0+ln*.24-.027, zs[0]-r-.02)) if fine() else None
        if fine():
            m.join(front(gauge(.04, .8), 0, y0-front_gap*.25-mr, zs[0]))
    else:
        m.join(pipe([(0, y0-front_gap*.25, zs[-1]), (0, y0-front_gap*.25, .012)], mr, COPPER, ends=(False, True)))
        panel(m, "tanks", sx, sy, sz, t, .30, .16, .8, ("lightgreen", "lightgreen", "lightgreen"))
    return m


def cooler(sx, sy, sz):
    """Finned core between two headers, with the pump that drives it below."""
    t = bar_size(sx, sy, sz)
    m = cage(sx, sy, sz, RIB)
    z0, z1 = sz*.40, sz-t-min(.27, max(.18, sz*.25))
    if sz > 1.9:
        z1 = sz-t-.03
    w, d = sx-2*t-.03, sy-2*t
    y = -sy/2+t+d*.45
    hr = max(.022, min(.09, w*.07))
    cw = w-4*hr
    m.join(P.box(cw, d*.55, z1-z0, BLACK, 0, (0, y+d*.05, (z0+z1)/2)))
    if fine():
        for x in np.linspace(-cw/2, cw/2, int(np.clip(cw/.022, 12, 46))):
            m.join(P.box(.004, .05, z1-z0-.01, "bare", 0, (x, y-d*.225-.018, (z0+z1)/2)))
        for z in np.linspace(z0+.03, z1-.03, int(np.clip((z1-z0)/.07, 3, 12))):
            m.join(P.rod((-cw/2-hr*.5, y-d*.225-.022, z), (cw/2+hr*.5, y-d*.225-.022, z), .011, COPPER, 10))
    for z in (z0, z1):
        m.join(P.box(cw+.02, d*.55+.06, .02, DGREY, .003, (0, y+d*.03, z)))
    for s in (-1, 1):
        x = s*(w/2-hr*1.3)
        m.join(P.cyl(hr, z1-z0+.03, STEEL, 20, bevel=.006).at(x, y-d*.1, z0-.015))
        m.join(coil(hr, .02, hr*.3, STEEL).at(x, y-d*.1, z1-.02))
    # pump
    pr = min(z0*.30, w*.20, d*.42)
    zp, yp = .06+t+pr*.95, -sy/2+t+d*.42
    v = P.lathe([(0, -pr*.34), (pr*.94, -pr*.34), (pr*1.06, -pr*.2), (pr*1.06, pr*.2), (pr*.94, pr*.34), (0, pr*.34)], SAGE, 32)
    m.join(v.turned("y", 90).at(-w*.22, yp, zp))
    m.join(P.cyl(pr*.78, w*.42, DGREY, 28, bevel=.008).turned("y", 90).at(-w*.22+pr*.36, yp, zp))
    if fine():
        for x in np.linspace(-w*.22+pr*.75, -w*.22+pr*.36+w*.36, 6):
            m.join(coil(pr*.76, w*.018, pr*.12, DGREY).turned("y", 90).at(x, yp, zp))
        m.join(P.box(pr*.7, pr*.5, pr*.3, BLACK, .005, (0, yp, zp+pr*.95)))
    m.join(P.box(w*.7, pr*1.3, .02, DGREY, .003, (0, yp, .06+t*.4))).join(P.box(w*.30, pr*.9, zp-.06-t*.4-pr*.5, DGREY, .004, (w*.02, yp, (zp-pr*.5+.06+t*.4)/2)))
    q = hr*.8
    m.join(pipe([(-w*.22, yp, zp+pr*.95), (-w*.22, yp, z0-pr*.25), (-w/2+hr*1.3, y-d*.1, z0-pr*.25), (-w/2+hr*1.3, y-d*.1, z0-.01)], q, STEEL, q*1.6))
    m.join(pipe([(w/2-hr*1.3, y-d*.1, z0-.01), (w/2-hr*1.3, y-d*.1, .012)], q, ORANGE))
    low = panel(m, "cooler", sx, sy, sz, t, .34, None if sz <= 1.9 else .2, .45)
    return m


def insulator(r, h):
    """Stack of ceramic skirts with a copper cap."""
    n = 4
    p = [(r*.62, 0)]
    for k in range(n):
        z = h*.80*k/n
        p += [(r, z+h*.03), (r*.94, z+h*.08), (r*.58, z+h*.13), (r*.58, z+h*.80/n)]
    m = P.lathe(p+[(r*.45, h*.80)], CERAMIC, 28)
    return m.join(P.lathe([(r*.5, h*.78), (r*.5, h*.92), (r*.40, h*.96), (0, h*.96)], COPPER, 20))


def covers(m, sx, sy, z0, z1):
    """Bolted covers with a vent on both sides of a cabinet."""
    for e in (-1, 1):
        c = bolted(sy-.06, z1-z0, DGREY, .010, .25).join(louvre((sy-.06)*.6, min(.22, (z1-z0)*.22), 5).at(0, (z1-z0)*.30, .010))
        m.join(front(c).turned("z", 90*e).at(e*sx/2, 0, (z0+z1)/2))
    return m


def shield(sx, sy, sz):
    top = sz*(.74 if sz < 2 else .80)
    m = P.box(sx, sy, top-.05, GREY, .012, (0, 0, (top+.05)/2))
    m.join(P.box(sx*1.0, sy*1.0, .03, DGREY, .006, (0, 0, top)))
    h, r = sz-top-.015, min(sx*.13, sy*.36, (sz-top)*.5)
    for e in (-1, 0, 1):
        m.join(insulator(r, h).at(e*sx*.31, 0, top+.013))
    if detail() < 2:
        m.join(P.box(sx*.70, r*.55, .010, COPPER, .002, (0, 0, sz-h*.04+.002)))
        for e in (-1, 0, 1):
            m.join(P.cyl(r*.18, .012, STEEL, 6).at(e*sx*.31, 0, sz-h*.04+.006))
    if not fine():
        return m
    covers(m, sx, sy, .12, top-.05)
    # doors on the front
    n = 1 if sx < .8 else 2
    dw, z0, z1 = (sx-.05)/n, .11, top-.05
    for i in range(n):
        x = -sx/2+.025+dw*(i+.5)
        d = P.box(dw-.012, z1-z0, .022, GREY, .005, (0, 0, .011))
        d.join(louvre(dw*.62, (z1-z0)*.20, 5).at(0, -(z1-z0)*.36, .022))
        s = 1 if i else -1
        for y in (-.34, .34):
            d.join(P.cyl(.011, .07, STEEL, 12).turned("x", 90).at(s*(dw/2-.004), y*(z1-z0)+.035, .024))
        d.join(handle(.12, BLACK, .008, .032).turned("z", 90).at(-s*(dw/2-.05), 0, .022))
        tri = [(-.055, -.045), (.055, -.045), (0, .055)]
        if i == 0:
            d.join(P.slab(tri, 0, .0025, YELLOW).at(0, -(z1-z0)*.08, .022))
            bolt_ = [(-.004, -.030), (.012, .004), (.001, .004), (.006, .034), (-.012, -.004), (.000, -.004)]
            d.join(P.slab([bolt_[0], bolt_[1], bolt_[2], bolt_[5]], 0, .001, INK).join(P.slab([bolt_[2], bolt_[3], bolt_[4], bolt_[5]], 0, .001, INK)).at(0, -(z1-z0)*.08, .0246))
        m.join(front(d, x, -sy/2, (z0+z1)/2))
    w = min(.36, sx*.8/n)
    hh = min(.2, (z1-z0)*.27)
    m.join(front(controls(NAMES["shield"], w, hh, .5), -sx/2+.025+dw/2, -sy/2-.018, min(1.5, z1-hh/2-.03)))
    # feed cables: from the end insulators down into the cabinet's side
    for s in (-1, 1):
        x = s*sx/2
        m.join(pipe([(s*sx*.31, sy*.0+r*.6, sz-h*.10), (s*(sx*.31), sy*.36, sz-h*.12), (s*sx*.31, sy*.36, top+.016)], max(.010, r*.16), RED if s > 0 else BLACK, .04, (False, True)))
    return m


def air_plant(sx, sy, sz):
    """Three scrubber bottles on one manifold, over a drawer for the filter."""
    t = bar_size(sx, sy, sz)*.8
    m = cage(sx, sy, sz, SAGE, t)
    dz = min(.26, sz*.26)
    m.join(P.box(sx-2*t, sy-t*1.5, dz, SAGE, .006, (0, 0, .055+t+dz/2)))
    if fine():
        m.join(front(P.box(sx-2*t-.03, dz-.03, .014, RIB, .004, (0, 0, .007)).join(handle(min(.16, sx*.35), BLACK, .008, .03).at(0, -dz*.10, .014)).join(words("FILTER", min(.03, dz*.16)).at(0, dz*.24, .014)), 0, -sy/2+t*.75, .055+t+dz/2))
    z0 = .06+t+dz
    hc = min(.26, max(.15, sz*.24))
    z1 = sz-t-hc-.02 if sz < 1.6 else sz-t-.10
    r = min((sx-2*t)/6*.92, (sy-2*t)*.36)
    y = .02
    for e in (-1, 0, 1):
        x = e*(sx-2*t)/3
        m.join(P.lathe([(r*.7, 0), (r, r*.2), (r, (z1-z0)*.80), (r*.72, (z1-z0)*.88), (r*.36, (z1-z0)*.90), (r*.36, z1-z0), (0, z1-z0)], TAG if e else RIB, 28).at(x, y, z0))
        for k in (.22, .62):
            m.join(coil(r, .025, .005, STEEL).at(x, y, z0+(z1-z0)*k))
        m.join(coil(r*.36, .03, r*.16, BLACK).at(x, y, z1-.03))
    m.join(P.rod((-(sx-2*t)/3-r*.4, y, z1+.005), ((sx-2*t)/3+r*.4, y, z1+.005), r*.34, STEEL, 20))
    if fine():                                                 # ribbed hose from the manifold to the duct in the floor
        x = sx/2-t-r*.34-.01
        yy = -sy/2+t*1.2+r*.3 if sy > .4 else y+r*.8
        m.join(front(valve(min(.06, r*.8), .05, YELLOW), -(sx-2*t)/3, y-r*.30, z1+.005)) if sz > .8 else None
        if sy > .4:
            path = [((sx-2*t)/3, y-r*.2, z1+.005), ((sx-2*t)/3, yy, z1), (x, yy, z0+.05), (x, yy, z0)]
            m.join(pipe(path, r*.24, BLACK, .06))
    panel(m, "air_plant", sx, sy, sz, t, .36, hc, .65)
    return m


def scanner(sx, sy, sz):
    """Rack of slide-out signal boxes, wired across the front."""
    m = P.box(sx, sy-.03, sz-.05, DGREY, .010, (0, .015, (sz+.05)/2))
    f = -sy/2+.03
    for e in (-1, 1):
        m.join(P.box(.03, .04, sz-.06, GREY, .004, (e*(sx/2-.015), f-.010, (sz+.05)/2)))
    if not fine():
        return m
    covers(m, sx, sy-.06, .12, sz-.05)
    w, top = sx-.07, sz-.03
    head = min(.17, sz*.24)
    m.join(front(P.box(w, head-.01, .02, BLACK, .004, (0, 0, .01)).join(P.box(min(w*.42, .4), head*.72, .004, DGREY, 0, (-w*.24, 0, .021)))
                 .join(words(NAMES["scanner"], min(.030, w*.06)).at(w*.22, head*.18, .02)).join(lamp("lightgreen").at(w*.12, -head*.22, .02)).join(lamp("lightgreen").at(w*.20, -head*.22, .02)).join(lamp("lightamber").at(w*.28, -head*.22, .02)), 0, f, top-head/2))
    g = min(head*.30, w*.10)
    for x in (-w*.36, -w*.36+g*2.8):
        m.join(front(gauge(g, .4 if x < -w*.3 else .7), x, f-.022, top-head/2))
    n = int(np.clip((top-head-.10)/.17, 2, 9))
    h = (top-head-.10)/n
    names = ("RANGE", "PHASE", "MIXER", "CLOCK", "GAIN", "STORE", "FILTER", "RELAY", "POWER")
    prev = None
    for k in range(n):
        z = top-head-h*(k+.5)
        b = P.box(w, h-.010, .022, GREY if k % 3 else RIB, .004, (0, 0, .011))
        for e in (-1, 1):
            b.join(handle(min(.10, h*.62), STEEL, .006, .03).turned("z", 90).at(e*(w/2-.03), 0, .022))
        b.join(words(names[k], min(.018, h*.13), screws=False).at(-w*.18, h*.28, .022))
        for i in range(4):
            b.join(lamp(("lightgreen", "lightgreen", "lightamber", "lightgreen")[(i+k) % 4], .006).at(-w*.30+i*.032, 0, .022))
        for i in range(3):
            b.join(P.cyl(.011, .016, STEEL, 12).at(w*.08+i*.045, -h*.10, .022))
        b.join(knob(.014, 40*k).at(-w*.22, -h*.27, .022))
        m.join(front(b, 0, f, z))
        jack = np.array([w*.08+(k % 3)*.045, f-.040, z-h*.10])
        if prev is not None:                                  # patch cables hang between neighbours
            mid = (jack+prev)/2+(0, -.05, -h*.25)
            m.join(P.tube([prev, prev+(0, -.03, 0), mid, jack+(0, -.03, 0), jack], .006, (RED, BLACK, YELLOW)[k % 3], 8, .05))
        prev = np.array([w*.08+((k+1) % 3)*.045, f-.040, z-h*.10])
    m.join(front(louvre(w*.8, .07, 3), 0, f, .10))
    return m


def engines(sx, sy, sz):
    """Turbopumps in a row, one for each main rocket on the ships, fed from a header along the floor."""
    t = bar_size(sx, sy, sz)
    n = 4 if sx/sz > 1.15 else 2
    p = (sx-2*t)/n
    r = min(p*.38, sy*.30)
    m = P.box(sx, sy, .05, DGREY, .006, (0, 0, .075))
    zh = .10+r*.42
    m.join(P.rod((-sx/2+t, -sy/2+r*.45+.02, zh), (sx/2-t, -sy/2+r*.45+.02, zh), r*.30, ORANGE, 24))
    for e in (-1, 1):                                          # blind flanges on the header's ends
        x = e*(sx/2-t)
        m.join(P.cyl(r*.44, r*.16, STEEL, 24, bevel=.003).turned("y", 90).at(x-r*.08, -sy/2+r*.45+.02, zh))
        m.join(bolts(round_about(r*.37, 6, 0), .006, .006).turned("y", 90*e).at(x+e*r*.08, -sy/2+r*.45+.02, zh))
    zv, y = max(sz*.33, zh+r*.75), sy*.08
    h = sz-zv
    for i in range(n):
        x = -sx/2+t+p*(i+.5)
        s = 1 if i % 2 else -1
        m.join(P.box(r*1.3, r*1.3, zv-r*.3-.09, DGREY, .006, (x, y, (zv-r*.3+.09)/2)))
        m.join(P.lathe([(0, -r*.32), (r*1.0, -r*.32), (r*1.16, -r*.14), (r*1.16, r*.14), (r*1.0, r*.32), (r*.55, r*.38)], "bare", 40).at(x, y, zv))     # volute
        m.join(P.lathe([(r*.55, 0), (r*.62, h*.10), (r*.78, h*.14), (r*.78, h*.60), (r*.86, h*.60), (r*.86, h*.66), (r*.74, h*.68), (r*.60, h*.86), (r*.26, h*.90), (r*.26, h*.96), (0, h*.96)], GREY, 36).at(x, y, zv+r*.36))
        if detail() < 2:
            for k in range(4 if fine() else 2):
                m.join(coil(r*.76, h*.03, r*.09, DGREY).at(x, y, zv+r*.36+h*(.20+.10*k)))
            # outlet: round to the back and out through the wall
            m.join(pipe([(x+s*r*1.0, y, zv), (x+s*r*1.0, sy/2+.08, zv)], r*.24, COPPER, ends=(False, True)))
            m.join(pipe([(x, -sy/2+r*.45+.02, zh), (x, y-r*.8, zh+r*.2), (x, y-r*.8, zv-r*.1)], r*.20, ORANGE, r*.3, (False, False)))
        if fine():
            m.join(bolts([(x+a, y+b, zv+r*.36+h*.66) for a, b, _ in round_about(r*.80, 10)], max(.007, r*.045), .010))
            m.join(front(valve(r*.40, .06, RED if i % 2 else YELLOW), x, y-r*1.14, zv))
            m.join(front(gauge(min(.05, r*.28), .5+.1*(i % 3)), x, y-r*.78, zv+r*.36+h*.42))
            m.join(front(words(str(i+1), min(.07, r*.4)), x, y-r*.92, zv+r*.36+h*.25)).join(P.box(.03, r*.30, .03, DGREY, .003, (x, y-r*.80, zv+r*.36+h*.25)))
    zp = min(1.5, sz-.14)
    if fine():
        w = .40
        zc = min(zp, sz-.12)
        m.join(P.box(.05, .05, zc+.08-.09, DGREY, .005, (0, -sy/2+.05, (zc+.08+.09)/2)))
        m.join(front(controls(NAMES["engines"], w if n == 4 and p > .45 else .34, .20, .6, ("lightgreen", "lightamber", "lightgreen")), 0, -sy/2+.03, zc))
        for i in range(n):                                    # sense lines gathered to the panel's back
            x = -sx/2+t+p*(i+.5)
            m.join(P.tube([(x, y-r*.60, zv+r*.36+h*.66), (x, -sy/2+.10, zc+.07), (np.sign(x)*.10, -sy/2+.10, zc+.07), (np.sign(x)*.10, -sy/2+.04, zc-.02)], .007, STEEL, 8, .05))
    return m


BUILD = {"reactor": reactor, "cooler": cooler, "shield": shield, "long_drive": long_drive, "air_plant": air_plant, "scanner": scanner, "engines": engines, "tanks": tanks}


def unit(kind, sx, sy, sz, hang=0.0):
    """One of the eight ship parts, standing on its slide-out rails."""
    if kind == "tanks":
        m = tanks(sx, sy, sz, hang)
        return m if hang else m.join(skid(sx, sy))
    m = BUILD[kind](sx, sy, sz).join(skid(sx, sy))
    if fine():
        m.join(handle(min(.3, sx*.5), YELLOW, .014, .05).turned("x", 90).at(0, -sy/2-.001, .05+bar_size(sx, sy, sz)*.5))
    return m
