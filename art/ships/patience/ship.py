"""Ostrell Patience, 300 m carrier. One thick faceted wedge with a hangar right through her middle.

Forward: a flat deck and a blunt nose. Amidships: the hangar, open to both sides through sawtooth doors
and to the ground by a 41 m belly ramp. Behind it the crew decks round one stair, and over them the tower.
`build(wreck=True)` is the same ship nine years after she was lost: see patience_wreck/ship.py.
"""
import functools
import math
import numpy as np
from shipkit import Mesh, Ship, T, chain, detail, fine, parts, prims as P, rot, set_round
from shipkit.mats import STEEL, pal
from stoat import ostrell as O
from . import crew, decks as D, kit as K, outfit as F

LENGTH, ORIGIN, GROUND = 300.0, 150.0, -35.0
#      y     belly          chine low      chine high   shoulder   roof       roof middle
ROWS = [(-150, (26, -12), (38, -10), (40, -1), (29, 9), (16, 11)),
        (-128, (32, -18), (40.5, -16.5), (43, -2.5), (31, 11), (17.5, 13.5)),
        (-80, (36, -18), (43, -17), (45, -2), (32, 11.5), (18, 14)),
        (44, (36, -18), (43, -17), (45, -2), (32, 11.5), (18, 14)),
        (113, (31, -17.4), (35, -15), (37, -4), (26, 4), (13, 6)),
        (138, (17, -12), (20, -10.4), (22, -4.8), (15, .5), (7, 1.6)),
        (150, (7, -7.6), (9, -6.8), (10, -4.8), (7, -2.6), (3, -2))]
HULL = O.Facet([(y+ORIGIN, [(0, p[0][1]), *p, (0, p[-1][1])]) for y, *p in ROWS], ORIGIN, 3)
S = lambda y: y+ORIGIN
Q = lambda y, z, port=False: HULL.q_at(S(y), z, port)
CAST = K.CAST
LIFT = .45                                                       # how far armour stands off the frame
DOOR_IN, DOOR_OUT = LIFT+.34, LIFT+.92                            # inner and outer face of the hangar doors, clear of the armour
GONE = []                                                        # plates the wreck has lost, as (s0, s1, q0, q1)
HELD = [(-43.7, 21.5, -14.4), (16.4, -47.1, 14.5), (-7.4, 67.2, 11.5), (17, 28, 14)]    # fittings whose plate has held
TURRETS = (("fore_left", -10, 88), ("fore_right", 10, 88), ("mid", 0, -30), ("stern", 0, -116))
GUARDS = [(x*(11 if y > 44 else 15.5), y) for y in (108, 30, -108) for x in (1, -1)]
HELD += [(x, y, HULL.point(S(y), .5)[2]) for x, y in [t[1:] for t in TURRETS]+GUARDS]    # a gun needs a deck under it

HANGAR = (-52, -10, -16.3, -5.0)                                 # y0, y1, sill, head of both side doors
RAMP = (-53, -12, 5.0)                                           # y0, y1, half width
rq = HULL.cq(1)*RAMP[2]/36
DOORS = [(S(HANGAR[0]), S(HANGAR[1]), *sorted((Q(-30, HANGAR[2], p), Q(-30, HANGAR[3], p)))) for p in (False, True)]
BELLY = [(S(RAMP[0]), S(RAMP[1]), 0.0, rq), (S(RAMP[0]), S(RAMP[1]), 1-rq, 1.0)]
LOCK = (S(19.4), S(20.6), *sorted((Q(20, -16.3, True), Q(20, -14.2, True))))
BREACH = (S(-63), S(-31), *sorted((Q(-30, -17.0, True), Q(-30, 7.0, True))))
TIERS = [((-15, -100), (15, -40), 13.6, 20.2, 1.2, 4.0), ((-11.5, -92), (11.5, -45), 20.2, 26.4, .9, 2.4)]


@functools.cache
def plan(wreck):
    holes = DOORS+BELLY+[LOCK]+([BREACH] if wreck else [])
    c = [HULL.cq(k) for k in range(6)]
    qs = [c[0]+(c[1])*f for f in (1/3, 2/3)]+[(c[2]+c[3])/2, c[3]+(c[4]-c[3])/3, c[3]+(c[4]-c[3])*2/3, (c[4]+c[5])/2]
    return square_ends(O.Plating(HULL, 0, LENGTH, qs, (7, 15), holes, seed=171, tooth=2.6))


def square_ends(pl):
    """A saw joint only where both plates have it. Where an opening cut one of the two, the other ends square, or a notch shows the frame."""
    key = lambda c, s: (round(s, 5), round(c[2], 5), round(c[3], 5))
    low = {key(c, c[1]) for c in pl.cells if c[6]}               # toothed upper ends, by where they are
    high = {key(c, c[0]) for c in pl.cells if c[5]}              # toothed lower ends
    pl.cells = [(*c[:5], c[5] and key(c, c[0]) in low, c[6] and key(c, c[1]) in high) for c in pl.cells]
    return pl


def sign(ship, y, z, w, h, port, mesh, mat="armourdark"):
    """A steel plate on the hull's side with raised lettering on it."""
    p, lay = F.plate(HULL, S(y), z, w, h, port, Q0, LIFT+.08, mat)
    ship.outside.join(p).join(lay(mesh))


def Q0(s, z, port):
    return HULL.q_at(s, z, port)


def bare(o):
    """Is the plate under this spot of the hull gone?"""
    s, q = S(o[1]), Q(o[1], o[2], o[0] < 0)
    return any(a < s < b and c < q < d for a, b, c, d in GONE)


NUDGES = sorted(((x, y) for x in (0, .45, -.45, .9, -.9) for y in (0, .5, -.5, 1, -1)), key=lambda p: math.hypot(*p))


def on_plate(wreck):
    """Tells whether a box on the side, in s and q, lies on one plate of armour, which is still there."""
    pl = plan(wreck)
    plates = [(c, pl.outline(c)) for c in pl.cells if tuple(c[:4]) not in GONE]
    def fits(s, q, ds, dq):
        spots = [(s+a*ds, q+b*dq) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        return any(c[2] < q < c[3] and all(inside(*p, o) for p in spots) for c, o in plates)
    return fits


def inside(x, y, o):
    """Is a spot inside an outline?"""
    hit = False
    for (a, b), (c, d) in zip(o, o[1:]+o[:1]):
        if (b > y) != (d > y) and x < a+(c-a)*(y-b)/(d-b):
            hit = not hit
    return hit


def windows(m, quad, rows, every=2.6, size=(1.0, .62), skip=.18, seed=1, out=.06, mat="lightwarm", ends=.04):
    """Rows of small lit windows on a flat face (corners as you see it, bottom left first)."""
    a, b, c, d = (np.asarray(q, float) for q in quad)
    n = np.cross(b-a, d-a)
    n /= np.linalg.norm(n)
    rng = np.random.default_rng(seed)
    for v in rows:
        p, q = a+(d-a)*v, b+(c-b)*v
        ln = np.linalg.norm(q-p)
        r, k = (q-p)/ln, int(ln*(1-2*ends)/every)
        u = np.cross(n, r)
        for i in range(k):
            if rng.random() < skip:
                continue
            o = p+r*(ln*ends+every*(i+.5))+n*out
            pane(m, o, r, u, n, size, mat)


def pane(m, o, r, u, n, size, mat):
    w, h = size[0]/2, size[1]/2
    m.add([o+r*a*w+u*b*h for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], mat)
    if fine():                                                   # frame round each, let into the armour
        m.join(FRAME(w, h, n, r, u, o))


def side_windows(m, y0, y1, rows, port, seed, fits, mat="lightwarm", every=3.1, size=(1.0, .62), skip=.18):
    """Rows of windows on the armour of the hull's side. One without a plate all round it moves a little, or is left out."""
    rng, lo, hi = np.random.default_rng(seed), HULL.cq(3, port), HULL.cq(4, port)
    k = int((y1-y0)*.92/every)
    for v in rows:
        for i in range(k):
            if rng.random() < skip:
                continue
            s, q = S(y0+(y1-y0)*.04+every*(i+.5)), lo+(hi-lo)*v
            per = HULL.perimeter(s)
            s, q = next(((s+x, q+y/per) for x, y in NUDGES if fits(s+x, q+y/per, size[0]/2+.3, (size[1]/2+.3)/per)), (None, None))
            if s is None:
                continue
            at = lambda ds, dq: np.array(HULL.point(s+ds, q+dq/per, LIFT+.1))
            r, u = at(.3, 0)-at(-.3, 0), at(0, .2)-at(0, -.2)
            r, u = (-r if port else r)/np.linalg.norm(r), u/np.linalg.norm(u)*np.sign(hi-lo)
            n = np.cross(r, u)
            pane(m, at(0, 0), r, np.cross(n, r)/np.linalg.norm(n), n/np.linalg.norm(n), size, mat)


def FRAME(w, h, n, r, u, o, wide=.12, proud=.05, deep=.24):
    """Steel frame round a window of half size w, h, open behind."""
    ring = lambda e, d: [o+r*a*(w+e)+u*b*(h+e)+n*d for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    v = ring(0, 0)+ring(0, proud)+ring(wide, proud)+ring(wide, -deep)
    return Mesh().add([tuple(q) for q in v], [(k*4+i, k*4+(i+1) % 4, k*4+4+(i+1) % 4, k*4+4+i)[::-1] for k in range(3) for i in range(4)], O.DGREY)


def basis(o, x, y, z):
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, o
    return m


def faces(lo, hi, z0, z1, top, nose, tail=0.0, cut=3.0):
    """The four big faces of an O.wedge, bottom left first seen from outside."""
    (x0, y0), (x1, y1) = lo, hi
    c, t = cut, top
    B = [(x0+c, y0), (x1-c, y0), (x1, y0+c), (x1, y1-c), (x1-c, y1), (x0+c, y1), (x0, y1-c), (x0, y0+c)]
    U = [(x0+t+c, y0+t+tail), (x1-t-c, y0+t+tail), (x1-t, y0+t+tail+c), (x1-t, y1-t-nose-c), (x1-t-c, y1-t-nose), (x0+t+c, y1-t-nose), (x0+t, y1-t-nose-c), (x0+t, y0+t+tail+c)]
    f = lambda i, j: [(*B[i], z0), (*B[j], z0), (*U[j], z1), (*U[i], z1)]
    return {"aft": f(0, 1), "right": f(2, 3), "front": f(4, 5), "left": f(6, 7)}, [(*p, z1) for p in U]


def lost(c, rng):
    """Has the wreck lost this plate?"""
    y, q = (c[0]+c[1])/2-ORIGIN, (c[2]+c[3])/2
    box = np.array([HULL.point(a, b) for a in c[:2] for b in c[2:4]])
    held = any(np.all((box.min(0)-1 < p) & (box.max(0)+1 > p)) for p in HELD)
    near = math.hypot(y+45, 0 if .55 < q < .95 else 80)
    return rng.random() < (.62 if near < 38 else .30 if near < 75 else .09) and not held


def armour(ship, wreck):
    """The frame, and the plates over it in twelve groups."""
    pl, h, out = plan(wreck), HULL, ship.outside
    holes = DOORS+BELLY+[LOCK]+([BREACH] if wreck else [])
    if fine():
        s = h.lines(25, [e for a in holes for e in a[:2]])
        q = h.qlines(16, [e for a in holes for e in a[2:]])
        out.join(h.skin(s, q, "darkmetal", holes=holes))
    out.join(h.cap(h.s1, "armourbelly", True))
    rng, belly, roof = np.random.default_rng(9), h.cq(2), h.cq(4)
    parts, frames = {}, Mesh()
    GONE.clear()
    for c in pl.cells:
        y, q = (c[0]+c[1])/2-ORIGIN, min(c[2], 1-c[3])
        if wreck and lost(c, rng):
            GONE.append(tuple(c[:4]))
            if detail() < 2:                                     # ribs and stringers where the plate was
                n = max(2, round((c[1]-c[0])/3.2))
                for i in range(n):
                    a = c[0]+(c[1]-c[0])*(i+.5)/n
                    frames.join(O.beam(h.point(a, c[2], .12), h.point(a, c[3], .12), .3, "bare" if i % 3 else "darkmetal", .24))
                qm = (c[2]+c[3])/2
                frames.join(O.beam(h.point(c[0], qm, .1), h.point(c[1], qm, .1), .22, "darkmetal"))
            if not fine():
                p = [(c[1], c[2]), (c[1], c[3]), (c[0], c[3]), (c[0], c[2])]
                frames.add([h.point(*v) for v in p], [(0, 1, 2, 3)], "darkmetal")
            continue
        if y > 113:
            name = "plate_nose"
        elif y < -128:
            name = "plate_tail"
        elif q < belly-1e-4:
            name = "plate_belly_" + ("fore" if y > -8 else "aft")
        elif q >= roof-1e-4:
            name = "plate_back_" + ("fore" if y > -8 else "aft")
        else:
            name = "plate_%s_%s" % ("left" if c[2] >= .5 else "right", "bow" if y > 44 else "waist" if y > -62 else "quarter")
        r, dent = rng.random(), -min(.04, abs(float(rng.normal(0, .035))))
        mat = "armourbelly" if q < belly-1e-4 or (y > 138) else "armourdark" if r < .16 else "armour"
        if wreck and .55 < (c[2]+c[3])/2 < .97 and math.hypot(y+46, 0) < 34 and r > .35:
            mat = pal("#2A2826", .9, .1)                         # scorched
        m = parts.get(name) or parts.setdefault(name, ship.part(name))
        o = pl.outline(c, .07 if fine() else 0) if fine() else [(c[1], c[2]), (c[1], c[3]), (c[0], c[3]), (c[0], c[2])]
        n, up = len(o), LIFT*(1 if fine() else .9)+(dent if fine() else 0)
        top = [h.point(*v, up if fine() or v[0] < h.s1-.01 else 0) for v in o]   # far off, the bow plates meet the cap
        m.add(top, [tuple(range(n))], mat)
        if fine():
            m.add(top+[h.point(*v, -.02) for v in o], [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], mat)
    out.join(frames)
    for y in (-52, 0):
        ship.shape(f"hull_{'aft' if y else 'fore'}", [h.point(s, q) for s in ([0, 22, 70, 194] if y else [194, 263, 288, 300]) for q in h.corners()[:-1]])


def stern(ship, wreck):
    h, out = HULL, ship.outside
    a, b, c = h.outline(0, LIFT), h.outline(0, -1.0), h.outline(9, -1.0)
    n = len(a)
    f = [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)]
    out.add(a+b, f, O.DGREY).add(b+c, f, "armourdark").join(h.cap(9, "armourdark", out=-1.0))    # not a throat: that glows when the engines burn
    for i, x in enumerate((-25.5, -15.3, -5.1, 5.1, 15.3, 25.5)):
        out.join(P.bell(4.4, 7.4, outer=CAST, n=48).moved(chain(T(x, -149.2, -.6), rot("x", -90))))
        ship.engine(f"engine_main_{i+1}", (x, -149.2, -.6), (0, -1, 0), 4.4)
        if detail() < 2:
            for a in range(0, 360, 60):                          # thrust struts from the bulkhead to the bell's waist
                k, q = math.cos(math.radians(a)), math.sin(math.radians(a))
                out.join(P.rod((x+k*4.1, -141.0, -.6+q*4.1), (x+k*2.85, -143.6, -.6+q*2.85), .22, "bare" if a % 120 else O.DGREY, 10))
            for a, m in ((35, O.RED), (155, "bare"), (275, O.DGREY)):
                k, q = math.cos(math.radians(a)), math.sin(math.radians(a))
                out.join(P.tube([(x+k*3.5, -141.0, -.6+q*3.5), (x+k*3.6, -142.4, -.6+q*3.6), (x+k*2.3, -142.7, -.6+q*2.3)], .20, m, 10, .5))
            out.join(P.ring(P.rounded(9.9, 9.9, 1.6, 2), P.rounded(9.1, 9.1, 1.4, 2), -.3, .3, O.DGREY).moved(chain(T(x, -146.4, -.6), rot("x", 90))))


def legs_and_lift(ship):
    out = ship.outside
    for y in (108, 54, -54, -108):
        for s, tag in ((1, "right"), (-1, "left")):
            name = {108: "bow", 54: "fore", -54: "aft", -108: "stern"}[y]
            x, z = s*25.9, -20.0
            top = HULL.point(S(y), 0)[2]
            o, i = 5.0, 4.15
            out.join(P.ring([(x+a, y+b) for a, b in ((o, o), (-o, o), (-o, -o), (o, -o))], [(x+a, y+b) for a, b in ((i, i), (-i, i), (-i, -i), (i, -i))], z, top, "armourbelly"))
            F.lift_rocket(ship, f"engine_lift_{name}_{tag}", x, y, z+.1, 3.4, top-LIFT-z-.1)
    for y, folds, name in ((90, -1, "fore"), (0, 1, "mid"), (-90, 1, "aft")):
        for s, tag in ((1, "right"), (-1, "left")):
            x, z = s*30.2, F.PIVOT
            y0, y1 = sorted((y-folds*2.6, y+folds*17.4))
            out.join(F.well(x, y, y0, y1, folds))
            F.leg(ship, f"gear_{name}_{tag}", x, y, z, GROUND, folds, -s if name == "mid" else 0)
            F.well_doors(ship, f"gear_{name}_{tag}", x, y, folds)


def tower(ship, wreck):
    """Two armoured steps, then the bridge with a window band all the way round."""
    out, lit = ship.outside, ship.part("windows_tower")
    for k, (lo, hi, z0, z1, top, nose) in enumerate(TIERS):
        out.join(O.wedge(lo, hi, z0, z1, "armour", 3.0, top, nose, .5))
        fs, rim = faces(lo, hi, z0, z1, top, nose, .5)
        for i, (n, q) in enumerate(fs.items()):
            windows(lit, q, (.36, .74), 2.4, seed=40+k*10+i, skip=.22)
        if detail() < 2:
            for a, b in zip(rim, rim[1:]+rim[:1]):
                out.join(O.beam(a, b, .4, O.DGREY))
        if fine():                                               # walkway rail round each step, 1.1 m high
            for a, b in zip(rim, rim[1:]+rim[:1]):
                a, b = np.array(a), np.array(b)
                m = max(1, int(np.linalg.norm(b-a)/2.2))
                for z in (.65, 1.25):
                    out.join(P.rod(a+(0, 0, z), b+(0, 0, z), .03, O.YELLOW, 5))
                for i in range(m):
                    p = a+(b-a)*i/m
                    out.join(P.rod(p, p+(0, 0, 1.25), .03, O.YELLOW, 5))
            for e in (-1, 1):                                    # buttresses
                for y in np.arange(lo[1]+8, hi[1]-8, 9):
                    x = e*(hi[0]+.1)
                    out.join(O.beam((x, y, z0), (x-e*top, y, z1), .8, "armourdark", .5))
    c = 1.0                                                      # its corners stay clear of the bridge's own
    sill = O.wedge((-9.3, -82), (9.3, -49.6), 26.4, 27.55, "armour", c, .15)
    roof = O.wedge((-9.5, -82.2), (9.5, -49.2), 29.55, 31.4, "armour", c, 1.0, 2.2, .6)
    sill.f, roof.f = sill.f[:8], roof.f[:9]                      # open inside: the bridge fills them
    out.join(sill).join(roof)
    for z in (27.5, 29.62):                                      # ledges between the glass and the room
        out.join(P.box(16, 1.0, .1, O.DGREY, 0, (0, -50.0, z))).join(P.box(18.4, 15.8, .1, O.DGREY, 0, (0, -74.1, z)))
        for e in (-1, 1):
            out.join(P.box(.65, 15.9, .1, O.DGREY, 0, (e*8.95, -59.05, z)))
    band = faces((-9.15, -81.9), (9.15, -49.8), 27.5, 29.6, .0, 0, 0, c)[0]
    for n, q in band.items():
        inside = n == "front" or n in ("left", "right")
        if n == "aft":
            out.add(q, [(0, 1, 2, 3)], "armourdark")
            continue
        q = [np.array(p) for p in q]
        if n != "front":                                         # real glass by the bridge, plate and lit windows behind
            t = .52 if n == "right" else .48
            mid0, mid1 = q[0]+(q[1]-q[0])*t, q[3]+(q[2]-q[3])*t
            g, r = ([mid0, q[1], q[2], mid1], [q[0], mid0, mid1, q[3]]) if n == "right" else ([q[0], mid0, mid1, q[3]], [mid0, q[1], q[2], mid1])
            out.add(r, [(0, 1, 2, 3)], "armourdark")
            windows(lit, r, (.5,), 2.2, seed=77)
            q = g
        out.add(q, [(0, 1, 2, 3)], "glass")
        if detail() < 2:
            k = max(2, round(np.linalg.norm(q[1]-q[0])/1.6))
            for i in range(k+1):
                out.join(O.beam(q[0]+(q[1]-q[0])*i/k, q[3]+(q[2]-q[3])*i/k, .14, O.DGREY))
    for (xa, ya), (xb, yb) in (((9.15, -49.8-c), (9.15-c, -49.8)), ((-9.15+c, -49.8), (-9.15, -49.8-c)), ((-9.15, -81.9+c), (-9.15+c, -81.9)), ((9.15-c, -81.9), (9.15, -81.9+c))):
        m = "glass" if ya > -60 else "armourdark"
        out.add([(xa, ya, 27.5), (xb, yb, 27.5), (xb, yb, 29.6), (xa, ya, 29.6)], [(0, 1, 2, 3)], m)
    # masts, dishes, aerials
    out.join(O.wedge((-1.6, -78), (1.6, -68), 31.3, 36.0, "armourdark", .6, .5, 3.5, .5))
    if detail() < 2:
        for x, y, z in ((-.9, -74, 38), (.9, -74, 37.2), (0, -76.5, 38.6)):
            out.join(P.rod((x, y, 35), (x, y, z), .09, STEEL, 6))
        for x, y, r in ((-6, -72, 1.6), (6, -76, 1.3)):
            out.join(P.cyl(.18, 1.8, STEEL, 8).at(x, y, 31))
            out.join(P.lathe([(.1, 0), (r*.6, .25), (r, .8)], O.RIB, 16).turned("x", -60).at(x, y, 32.8)).join(P.lathe([(.1, .02), (r*.6, .27), (r, .8)], O.RIB, 16).flipped().turned("x", -60).at(x, y, 32.8))
    ship.shape("tower", [(s*x, y, z) for s in (-1, 1) for x, y, z in ((15, -100, 13), (15, -42, 13), (10, -94, 26), (9, -82, 31), (9, -50, 31), (0, -72, 37))])


def hollow(ship):
    """Cut the roof and the tower's steps open where the lift shaft and the rooms under the bridge go through them."""
    for lo, hi in (((1.4, -66, 0), (5, -60, 27)), ((-9, -66, 26.2), (5, -57, 26.5))):
        planes = [(s*np.eye(3)[i], s*q[i]) for s, q in ((1, lo), (-1, hi)) for i in range(3)]
        for m in [p for p in ship.parts if p.where == "outside"]:
            near, far = [], []
            for f in m.f:
                v = np.array([m.v[k] for k in f[0]])+m.pivot
                (near if np.all(v.min(0) < hi) and np.all(v.max(0) > lo) else far).append(f)
            if near:
                m.f = near
                for mat in {f[1] for f in near}:
                    parts.cut(m, "gone", *((n, d-np.dot(n, m.pivot)) for n, d in planes), only=mat)
                m.f = far+[f for f in m.f if f[1] != "gone"]


def tails(ship, wreck):
    for side, tag in ((1, "right"), (-1, "left")):
        fix = (lambda m: m) if side > 0 else (lambda m: m.mirrored())
        mir = lambda p: (p[0]*side, p[1], p[2])
        short = wreck and side < 0                               # the wreck has lost most of the port tail
        root, tip = (0, -106, -145, 0, 3.4), (9, -118.5, -140.6, 0, 2.2) if short else (23, -127, -147, 0, 1.1)
        low = tuple(np.add(root, np.subtract(tip, root)*3.4/tip[0]))    # the rudder starts here, clear of the roof when it swings
        body = O.wing(root, tip, None, "armour", "armour", plates=(1 if short else 4, 1), lift=.3)[0].join(O.wing(root, low, None, "armour", "armour")[1])
        flap, a, b = O.wing(low, tip, None, "armour", "armour")[1:4]
        place = T(19, 0, 10.5) @ rot("y", -62)
        to = lambda p: mir((place @ np.r_[p, 1])[:3])
        ship.part(f"tail_{tag}").join(fix(body.moved(place)))
        O.hinged(ship, f"rudder_{tag}", fix(flap.moved(place)), to(a), to(b), f"rudder_{tag}", 25*side)
        ship.outside.join(fix(O.wedge((14.5, -134.5), (24.5, -100), 8.5, 13.6, "armourdark", 2, 1.4, 9, 1)))
        if short:
            rng = np.random.default_rng(3)
            for i in range(6):
                p = np.array(to((9, -119.5-i*2.6, 0)))
                ship.outside.join(O.beam(p, p+rng.uniform(-1.4, 1.4, 3)+(-.6, 0, 1.6), .22, "bare"))
        else:
            t = to((23.1, -130, 0))
            ship.outside.join(P.nav_light("lightred" if side < 0 else "lightgreen", .5).at(*t))
            ship.lamp(f"light_nav_{tag}", t, "#FF3A26" if side < 0 else "#54F08A", 4, 40, "nav")
        ship.shape(f"tail_{tag}", [(side*x, y, z) for x, y, z in ((18, -106, 9), (18, -145, 9), (30, -127, 31), (30, -147, 31), (20.5, -120, 9), (21, -140, 11))])


def guns(ship):
    r = lambda y: HULL.point(S(y), .5)[2]+LIFT
    for name, x, y in TURRETS:
        O.turret(ship, name, (x, y, r(y)-(.3 if y > 44 else 0)), 7.5, (-1.7, 1.7), 5, facing=180 if name == "stern" else 0,
                 points=("turret "+name.replace("_", " "),))
    for name, y in (("belly_fore", 72), ("belly_aft", -122)):
        O.turret(ship, name, (0, y, HULL.point(S(y), 0)[2]-LIFT), 6.5, (-1.4, 1.4), 4.4, down=True, points=("turret "+name.replace("_", " "),))
    if detail() < 2:                                             # small guns against missiles
        for k, (x, y) in enumerate(GUARDS):
            O.turret(ship, f"guard_{k+1}", (x, y, r(y)-.15), 2.2, (0,), 1.3, facing=180 if y < 0 else 0, points=(f"guard {k+1}",))


def details(ship, wreck):
    out, h = ship.outside, HULL
    lit, fits = ship.part("windows_hull"), on_plate(wreck)    # lit in the wreck too: "Lights Still On" in data/stories is about that
    for port in (False, True):
        for y0, y1, rows, k in ((-126, -82, (.22, .62), 1), (-78, 40, (.22, .62, .84), 2), (46, 58, (.3, .66), 3)):
            for ya, yb in ((-78, -65), (-29, 40)) if wreck and port and k == 2 else ((y0, y1),):    # none where the hole is
                side_windows(lit, ya, yb, rows, port, k+10*port, fits)
    # crew ladder up the port side by the lock, with the painted plate beside it
    if detail() < 2:
        for y in (22.3,):
            a, b = np.array(h.point(S(y), Q(y, -16.8, True), LIFT+.25)), np.array(h.point(S(y), Q(y, -2.4, True), LIFT+.25))
            c = np.array(h.point(S(y), h.cq(4, True), LIFT+.25))
            for p, q in ((a, b), (b, c)):
                m = np.eye(4)
                up = (q-p)/np.linalg.norm(q-p)
                m[:3, 0], m[:3, 2] = (0, -1, 0), up              # rungs along the ship, climbed from outside
                m[:3, 1], m[:3, 3] = np.cross(up, (0, -1, 0)), p
                ln = float(np.linalg.norm(q-p))
                out.join((K.ladder(ln, .5, O.YELLOW, .28, False) if fine() else P.ladder(ln, .5, O.YELLOW, 1.2)).moved(m))
        sign(ship, 25.2, -13.6, 3.2, 2.4, True, F.childrens_plate(), "armour")
    ship.mark("port_side", h.point(S(22.3), Q(22.3, -13.6, True), 1.6))
    ship.mark("painted_plate", h.point(S(25.2), Q(25.2, -13.6, True), .6))
    ship.mark("cam_belly", h.point(S(75), 0, .6))             # the bridge sees 7 degrees down, so landing needs a camera
    ship.mark("approach", (-190, 60, 10))
    if detail() < 2:
        for port in (False, True):
            sign(ship, 66, -8.4, 31, 4.5, port, F.words("PATIENCE", 2.7, O.TAG, .42))
            sign(ship, -104, -8.4, 16, 2.6, port, F.words("OSTRELL HEAVY", 1.25, O.TAG, .24))
    z = HULL.point(S(20), .5)[2]+LIFT
    out.join(P.box(14, 9, .24, "armourdark", .03 if fine() else 0, (0, 34.5, z-.05))).join(F.words("171", 5.6, O.TAG, .22).at(0, 34.5, z+.082))
    if detail() < 2:                                             # landing deck markings on the flat back
        for y in (14,):
            zz = z+.03
            out.join(P.lathe([(9.2, -.18), (9.2, .04), (8.6, .04), (8.6, -.18)], O.TAG, 48).at(0, y, zz))
            for e in (-1, 1):
                out.join(P.box(.6, 7, .22, O.TAG, 0, (e*2.2, y, zz-.07)))
            out.join(P.box(3.8, .6, .22, O.TAG, 0, (0, y, zz-.07)))
        for y in np.arange(-34, 44, 6):
            for e in (-1, 1):
                out.join(P.box(.4, 3, .22, O.YELLOW, 0, (e*16.4, y, z-.06)))
        for y in np.arange(-20, 44, 8):
            for e in (-1, 1):
                out.join(F.deck_lamp().at(e*17, y, z+.02))
    if fine():                                                   # vents, hatches and boxes at human size
        rng, put = np.random.default_rng(5), []
        for i in range(260):
            y = float(rng.uniform(-126, 108))
            x = float(rng.uniform(8, 10.5) if y > 44 else rng.uniform(15.6, 16.6))*(1 if i % 2 else -1)
            if y > 44:
                x *= 1-(y-44)/69*.22
            if (abs(y-88) < 10 and y > 44) or y < -98 or -36 < y < 47 or abs(y-108) < 3:
                continue
            make, r = F.FITTINGS[len(put) % len(F.FITTINGS)]
            if any(math.hypot(x-a, y-b) < r+q+.6 for a, b, q in put):
                continue
            put.append((x, y, r))
            slope = math.degrees(math.atan2(HULL.point(S(y+1), .5)[2]-HULL.point(S(y-1), .5)[2], 2))
            out.join(make().turned("z", 90*int(rng.integers(4))).turned("x", slope).at(x, y, HULL.point(S(y), .5)[2]+LIFT-.05))
        for port in (False, True):                               # service boxes along the waterline crease
            for i, y in enumerate(np.arange(-120, 108, 12.5)):
                if -76 < y < 20:
                    continue
                p = np.array(h.point(S(y), h.cq(2, port)+(.004 if not port else -.004), LIFT))
                a = np.array(h.point(S(y+1), h.cq(2, port)+(.004 if not port else -.004), LIFT))
                out.join(F.side_box().moved(F.at_basis(tuple(p), (a-p)*(-1 if port else 1), (0, 0, 1))))
        for y in (118, 126, 134):
            for e in (-1, 1):
                zz = HULL.point(S(y), .5)[2]+LIFT
                out.join(P.box(1.2, 1.6, .9, O.DGREY, .08, (e*4, y-.4, zz+.25))).join(F.probe().at(e*4, y+.4, zz+.35))
    for side, tag in ((1, "right"), (-1, "left")):
        for n, y, z, d in (("bow_side", 118, -6, (side, 0, 0)), ("stern_side", -136, -3, (side, 0, 0))):
            p = h.point(S(y), Q(y, z, side < 0), LIFT+.05)
            O.jets(ship, f"engine_{n}_{tag}", p, d, scale=9)
        for n, y in (("bow", 116), ("stern", -134)):
            O.jets(ship, f"engine_{n}_top_{tag}", (side*6, y, HULL.point(S(y), .5)[2]+LIFT), (0, 0, 1), scale=8)
            O.jets(ship, f"engine_{n}_under_{tag}", (side*7, y, HULL.point(S(y), 0)[2]-LIFT), (0, 0, -1), scale=8)
        p = h.point(S(112), Q(112, -10, side < 0), LIFT)
        if fine():
            out.join(F.landing_light().moved(F.at_basis(p, (0, side, 0), (0, 0, 1))))
        else:
            out.join(P.box(.9, 3.4, 1.4, O.DGREY, 0, p)).join(P.box(.06, 2.8, .30, "light", 0, (p[0]+side*.46, p[1], p[2])))    # as much light as the four lamps near by
        ship.lamp(f"light_landing_{tag}", p, "#FFF4E0", 60, 300, "landing", (side*.2, .5, -.8))
        # heat panels: long flaps on the shoulders that open once clear of the air
        for k, y in enumerate((60, 84)):
            a = [np.array(h.point(S(yy), h.cq(3, side < 0)+(h.cq(4, side < 0)-h.cq(3, side < 0))*f, LIFT+.32)) for yy, f in ((y, .12), (y+20, .12), (y+20, .9), (y, .9))]
            q = a if side > 0 else a[::-1]
            m = O.slab4(q, .55, 0, "armourdark").join(O.slab4(q[::-1], -.15, 0, pal("#4A3A30", .7, .2)))
            O.hinged(ship, f"panel_{'fore' if k else 'mid'}_{tag}", m, a[3], a[2], "panels", -58*side)
            at = lambda u, v, o: np.array(h.point(S(y+20*u), h.cq(3, side < 0)+(h.cq(4, side < 0)-h.cq(3, side < 0))*(.12+.78*v), LIFT+o))
            edge = h.cq(3, side < 0)+(h.cq(4, side < 0)-h.cq(3, side < 0))*.9
            rise = (h.cq(4, side < 0)-h.cq(3, side < 0))*.016
            if detail() < 2:                                     # a sill along the hull that the panel is hinged to, with a pin in it
                k_ = [np.array(h.point(S(yy), edge+e, LIFT-.05)) for yy, e in ((y+.1, .1*rise), (y+19.9, .1*rise), (y+19.9, rise), (y+.1, rise))]
                out.join(O.slab4(k_ if side > 0 else k_[::-1], .37, 0, O.DGREY)).join(P.rod(a[3], a[2], .09, STEEL, 8))
                for u in np.linspace(.06, .94, 6) if fine() else ():     # knuckles
                    c = a[3]+(a[2]-a[3])*u
                    out.join(P.rod(c-(a[2]-a[3])*.018, c+(a[2]-a[3])*.018, .17, K.CAST, 10))
            if detail() < 2:                                     # the hot pipes they uncover, between two headers on a dark plate
                n = 6 if fine() else 2
                v = [tuple(at(.02+.96*i/n, .02+.96*j/n, .09)) for i in range(n+1) for j in range(n+1)]
                f = [(i*(n+1)+j, (i+1)*(n+1)+j, (i+1)*(n+1)+j+1, i*(n+1)+j+1)[::side] for i in range(n) for j in range(n)]
                out.add(v, f, pal("#2A2826", .9))
            for v in np.linspace(.08, .92, 9) if fine() else ():
                out.join(P.rod(at(.03, v, .16), at(.97, v, .16), .10, K.COPPER, 6))
            for u in (.03, .97) if fine() else ():
                out.join(D.bar(at(u, .04, .14), at(u, .96, .14), .26, K.CAST))
        # rails to step off the top of the ladder by
    if fine():
        y, a = 22.3, h.cq(4, True)
        d = np.subtract(h.point(S(y), a-.01, 0), h.point(S(y), a, 0))
        d = d/np.linalg.norm(d)*(1 if d[0] > 0 else -1)
        o = np.array(h.point(S(y), a, LIFT))
        for e in (-.25, .25):
            p = o+np.array([0, e, 0])
            w = np.array(h.point(S(y), a, LIFT+.25))+np.array([0, e, 0])
            foot = .05+LIFT*bare(p+d*1.3)                        # down to the frame where the plate is gone
            out.join(K.tube([w, w+(0, 0, 1.1), p+d*1.3+(0, 0, 1.1), p+d*1.3-(0, 0, foot)], .022, O.YELLOW, 8, .25))


def seal(ship, hole, inn, out, wide, inset=0.0, back=None):
    """Lining of a hole through the frame and the armour, with a lip that the door closes on. back: the corners of the room's opening behind it."""
    s0, s1, q0, q1 = hole
    per, c = HULL.perimeter(s0), np.array(HULL.point((s0+s1)/2, (q0+q1)/2, out))
    ring = lambda e, o: [HULL.point(s, q, o) for s, q in ((s0-e, q0-e/per), (s1+e, q0-e/per), (s1+e, q1+e/per), (s0-e, q1+e/per))]
    v = np.array((back or [])+ring(-inset, inn)+ring(-inset, out)+ring(wide, out)+ring(wide, LIFT-.1))
    f = [(i*4+k, i*4+(k+1) % 4, i*4+4+(k+1) % 4, i*4+4+k) for i in range(len(v)//4-1) for k in range(4)]
    if np.dot(np.cross(v[1]-v[0], v[5]-v[0]), c-v[0]) < 0:       # the lining faces the middle of the hole
        f = [k[::-1] for k in f]
    ship.outside.add([tuple(p) for p in v], f, O.DGREY)


def hangar_doors(ship, wreck):
    """Two leaves a side with a sawtooth joint. They slide fore and aft along the outside of the hull."""
    y0, y1, zb, zt = HANGAR
    mid = (y0+y1)/2
    for port in (False, True):
        tag, s = ("left", -1) if port else ("right", 1)
        zs = np.linspace(zb-.35, zt+.7, 9)
        saw = [(mid+(1.1 if k % 2 else -1.1), z) for k, z in enumerate(zs)]
        for leaf, edge, slide in (("fore", y1+1.2, y1-mid+1.5), ("aft", y0-1.2, -(mid-y0+1.5))):
            if wreck and port and leaf == "aft":
                continue
            torn = wreck and port                                # two of its teeth are broken off and the lowest is chipped
            if torn:
                h = zs[1]-zs[0]
                saw = saw[:1]+[(mid-.35, zs[0]+.3*h), (mid+.25, zs[0]+.45*h)]+saw[1:2]+[(mid+.35, zs[2]-.45*h), (mid+.75, zs[2]-.2*h), (mid+.15, zs[2]+.1*h), (mid+1.0, zs[2]+.35*h)]+saw[3:5] \
                    + [(mid+.9, zs[5]), (mid+1.5, zs[5]+.3*h), (mid+.5, zs[6]-.3*h), (mid+1.25, zs[6]+.15*h), (mid+1.7, zs[6]+.5*h)]+saw[7:]
            ring = [(y, z) for y, z in saw]+[(edge, zs[-1]), (edge, zs[0])]
            o = [HULL.point(S(-30), Q(-30, z, port), DOOR_OUT) for _, z in ring]
            i = [HULL.point(S(-30), Q(-30, z, port), DOOR_IN) for _, z in ring]
            v = [(p[0], y, p[2]) for p, (y, _) in zip(o, ring)]+[(p[0], y, p[2]) for p, (y, _) in zip(i, ring)]
            k = len(ring)
            m = Mesh()
            fwd = (leaf == "aft") == (s > 0)                     # winding seen from outside
            f = [tuple(range(k)), tuple(range(k, 2*k))[::-1]]+[(a, k+a, k+(a+1) % k, (a+1) % k) for a in range(k)]
            m.add(v, f if fwd else [q[::-1] for q in f], "armourdark")
            for z in np.linspace(zb, zt, 4)[1:-1] if detail() < 2 else ():
                p = HULL.point(S(-30), Q(-30, z, port), DOOR_OUT+.05)
                ya, yb = sorted((edge, mid+(1.6 if leaf == "fore" else -1.6)))
                m.join(P.box(.25, yb-ya, .5, O.DGREY if fine() else "armourdark", .05, (p[0], (ya+yb)/2, z)))
            if fine():
                at = lambda y, z, o: (HULL.point(S(-30), Q(-30, z, port), DOOR_OUT+o)[0], y, z)
                ya, yb = sorted((edge, mid+(1.9 if leaf == "fore" else -1.9)))
                for y in np.linspace(ya+.6, yb-.6, 6):           # ribs, and the trucks it hangs from
                    m.join(D.bar(at(y, zb-.25, .05), at(y, zt+.5, .05), .30, O.DGREY, .34))
                    for z, e, r in ((zb-.40, 1, .165), (zt+.71, -1, .24)):
                        q = at(y, z, -.14)
                        m.join(P.box(.42, 1.5, .44, CAST, .04, (q[0]+s*.08, y, z+e*.24)))
                        for u in (-.45, .45):
                            m.join(P.cyl(r, .16, STEEL, 16).turned("y", 90).at(q[0]+s*.10-(.16 if s < 0 else 0), y+u, z))
                for (u0, w0), (u1, w1) in zip(saw, saw[1:]):     # yellow edge along the teeth
                    if torn and not (w0 >= zs[3]-.01 and w1 <= zs[4]+.01 or w0 >= zs[7]-.01):
                        continue                                 # the paint went with the teeth
                    e = .22 if leaf == "fore" else -.22
                    g = [at(u0, w0, .02), at(u1, w1, .02), at(u1+e, w1, .02), at(u0+e, w0, .02)]
                    m.add(g, [(0, 1, 2, 3), (3, 2, 1, 0)], O.YELLOW)
                for y, z, w, ln, curl, lean in ((mid+.75, zs[2]-.25*h, .8, 1.5, 1.1, .35), (mid+1.2, zs[6]-.1*h, 1.1, 2.1, -.9, -.5), (mid+1.3, zs[5]+.35*h, .45, 1.1, .7, .2)) if torn else ():
                    rows = [(at(y+.35-ln*t, z+lean*t-w*k*(1-.55*t), -.06+curl*t*t), at(y+.35-ln*t, z+lean*t+w*k*(1-.55*t), -.06+curl*t*t)) for t in np.linspace(0, 1, 5) for k in (.5,)]
                    q = [p for row in rows for p in row]         # a strip of skin that bent and did not break
                    m.add(q, [g for n in range(4) for g in ((2*n, 2*n+2, 2*n+3, 2*n+1), (2*n+1, 2*n+3, 2*n+2, 2*n))], pal("#5C5954", .8, .2))
            piv = (v[0][0], (edge+mid)/2, (zb+zt)/2)
            p = ship.part(f"door_hangar_{tag}_{leaf}", piv)
            p.join(m.at(*-np.array(piv)))
            ship.moves(p, f"door_hangar_{tag}", slide=slide, axis="y")
        x = s*42.6
        ship.door(f"door_hangar_{tag}", (x, mid, zb), (y1-y0, zt-zb), ("hangar", "outside"), airtight=True, seconds=12)
        ship.solid((s*44.0, mid, (zb+zt)/2), (1.8, y1-y0+2, zt-zb+1), door=f"door_hangar_{tag}")   # over the whole depth of the wall, so that no shape made from the hull is left in the opening
        for z, kind in ((zb-.1, "floor"), (zt+.1, "wall")) if not (wreck and port) else ():      # the way through the side, round the leaves: the hole took the wreck's
            ship.solid((s*43, mid, z), (2.2, y1-y0+2, .2), kind=kind)
        for y in (y0-.1, y1+.1):
            ship.solid((s*43, y, (zb+zt)/2), (2.2, .2, zt-zb))
        if not (wreck and port):
            ship.outside.join(HULL.jamb(*DOORS[port], 2.6, "armourdark"))
            seal(ship, DOORS[port], -.05, DOOR_IN-.03, .28)
        for z in (zb-.75, zt+1.1):                               # rails the leaves run on
            p = HULL.point(S(-30), Q(-30, max(z, -16.95), port), 0)
            ship.outside.join(P.box(1.2, 88, .3, "bare", .05, (p[0]+s*.68, mid, z)))
    # belly ramp
    a, b, w = RAMP
    fl = crew.D5
    L = b-a
    turn = -math.degrees(math.asin((fl-GROUND)/L))
    r = ship.part("door_ramp", (0, a, fl))
    r.join(P.box(2*w-.1, L-.1, .06, "deckdark", 0, (0, L/2, -.03))).join(P.box(2*w-.1, L-.1, 1.85, "armourbelly", .1, (0, L/2, -1.0)))
    for i in range(int(L/.8) if fine() else 0):
        r.join(P.box(2*w-1.4, .08, .016, O.DGREY, 0, (0, .6+i*.8, .004)))   # low and dull: bright ones broke into black blotches from across the hangar
    for e in (-1, 1):
        r.join(P.box(.25, L-.2, .02, O.YELLOW, 0, (e*(w-.45), L/2, .01)))
        if detail() < 2:                                         # beams under it, and hinges on the sill
            r.join(P.box(.5, L-1.6, .16, O.DGREY, 0, (e*2.6, L/2, -1.99)))
    for y in np.arange(1.6, L-1, 3.1) if fine() else ():
        r.join(P.box(2*w-.8, .26, .14, O.DGREY, 0, (0, y, -1.985)))
    ship.moves(r, "door_ramp", turn=turn, axis="x")
    run, drop = L*math.cos(math.radians(turn)), fl-GROUND
    c = (0, a+run/2, (fl+GROUND)/2-.15)
    ship.solid(c, (2*w-.2, L, .3), rot("x", turn), "ramp", "door_ramp", "open")
    ship.solid((0, (a+b)/2, fl-.1), (2*w, L, .2), kind="floor", door="door_ramp")
    ship.door("door_ramp", (0, a+1, fl), (2*w, 8.0), ("hangar", "outside"), airtight=True, seconds=14)
    jamb = Mesh()
    for (x0, y0_), (x1, y1_) in (((-w, a), (w, a)), ((w, a), (w, b)), ((w, b), (-w, b)), ((-w, b), (-w, a))):
        jamb.add([(x0, y0_, -18.4), (x1, y1_, -18.4), (x1, y1_, fl), (x0, y0_, fl)], [(3, 2, 1, 0)], "armourdark")
    ship.outside.join(jamb)
    if not wreck:
        ship.entry("entry", (0, a+run+1.5, GROUND), "door_ramp")
    for e in (-1, 1):                                            # its buttons stand on the feet of the middle legs
        ship.button("door_ramp", (e*28.3, 0, GROUND+1.45))
    # port lock: a hatch the size of a person
    off = LIFT+.12                                               # it slides along the outside of the armour, hung from a rail
    hatch = ship.part("door_port_lock", HULL.point(S(20), Q(20, -16.3, True), off))
    piv = np.array(hatch.pivot)
    top_q = Q(20, -14.12, True)
    pts = [HULL.point(s_, q_, off) for s_, q_ in ((LOCK[0]-.07, top_q), (LOCK[0]-.07, LOCK[3]), (LOCK[1]+.07, LOCK[3]), (LOCK[1]+.07, top_q))]
    hatch.join(O.slab4(pts[::-1], .1, 0, O.ORANGE).at(*-piv)).join(O.slab4(pts, .02, 0, O.RIB).at(*-piv))
    up = np.array(pts[0])-np.array(pts[1])
    if fine():
        c = np.mean([HULL.point(s_, q_, off+.105) for s_, q_ in ((LOCK[0], LOCK[2]), (LOCK[1], LOCK[3]))], 0)
        g = P.lathe([(.21, 0), (.20, .018), (.14, .018), (.13, .002), (0, .002)], [STEEL, STEEL, STEEL, "glass"], 20).turned("x", 90).at(0, 0, .55)
        g.join(K.quad(0, -.004, 0, .30, .16, O.BLACK)).join(P.box(.22, .018, .04, STEEL, 0, (0, -.010, 0)))
        for q in (.95, .20, -.24, -.95):
            g.join(K.quad(0, -.006, q, .86, .05, O.RIB))
        hatch.join(g.moved(F.at_basis(tuple(c), (0, -1, 0), up)).at(*-piv))
        for e in (-.45, .45):                                    # hangers on the rail
            g = P.box(.12, .05, .30, STEEL, 0, (0, -.03, 0)).join(P.cyl(.07, .06, CAST, 14).turned("x", 90).at(0, -.03, .11))
            hatch.join(g.moved(F.at_basis(HULL.point(S(20+e), Q(20, -14.05, True), off+.10), (0, -1, 0), up)).at(*-piv))
        for z, w in ((-13.92, .08), (-16.38, .06)):              # the rail and the guide at its foot, standing on the armour
            p = HULL.point(S(19.4), Q(20, z, True), LIFT+.12)
            ship.outside.join(P.box(.32, 2.9, w, "bare", 0, (p[0], 19.35, z)))
        b = F.at_basis(HULL.point(S(21.45), Q(21.45, -15.1, True), LIFT), (0, -1, 0), up)  # its button, beside the step
        ship.outside.join(P.box(.26, .24, .36, O.YELLOW, .02, (0, .04, 0)).join(K.disc(.05, .02, STEEL, 14).at(0, -.08, .05)).join(K.disc(.038, .045, "lightgreen", 14).at(0, -.08, .05)).join(P.tube([(0, -.02, .16), (0, -.02, 1.6), (0, .12, 1.6)], .025, O.BLACK, 6)).moved(b))
    ship.moves(hatch, "door_port_lock", slide=-1.3, axis="y")
    ship.door("door_port_lock", (-43, 20, -16.3), (1.2, 2.1), ("port_lock", "outside"), airtight=True, seconds=2)
    ship.solid((-43.5, 20, -15.2), (.3, 1.2, 2.2), door="door_port_lock")   # where the hull and its armour are, so that the way through both stays open
    for z, h, kind in ((-16.4, .2, "floor"), (-14.1, .2, "wall")):  # the way through the hull
        ship.solid((-42.65, 20, z), (1.0, 1.6, h), kind=kind)
    for y in (19.3, 20.7):
        ship.solid((-42.65, y, -15.25), (1.0, .2, 2.1))
    seal(ship, LOCK, -.5, off-.03, .06, .02, [(-42.1, y, z) for y, z in ((19.4, -14.2), (20.6, -14.2), (20.6, crew.D5), (19.4, crew.D5))])
    ship.outside.join(P.box(1.5, 1.6, .06, "grate", 0, (-44.2, 20, -16.45)))
    ship.solid((-44.2, 20, -16.52), (1.5, 1.6, .2), kind="floor")
    ship.button("door_port_lock", (-43.9, 21.45, -15.1))
    for y in (19.25, 20.75) if detail() < 2 else ():             # brackets for the step, and a rail each side that the hatch passes behind
        ship.outside.join(P.box(1.6, .08, .12, O.DGREY, 0, (-44.13, y, -16.5))).join(D.bar((-43.0, y, -17.05), (-44.85, y, -16.52), .08, O.DGREY))
        ship.outside.join(P.tube([(-44.28, y, -16.45), (-44.28, y, -15.35), (-44.90, y, -15.35), (-44.90, y, -16.45)], .025, O.YELLOW, 6, .1)).join(P.rod((-44.28, y, -15.9), (-44.90, y, -15.9), .018, O.YELLOW, 6))


def damage(ship):
    """The hole in the port side, what hangs in it, and what drifts beside it."""
    out, rng = ship.outside, np.random.default_rng(205)
    s0, s1, q0, q1 = BREACH                                      # q0 is the upper edge on the port side
    P_ = lambda s, q, o=0.0: np.array(HULL.point(s, q, o))
    for i, s in enumerate(np.arange(s0+1.5, s1, 3.6)):           # bent frames, some snapped
        cut0, cut1 = q0+(q1-q0)*rng.uniform(.10, .45), q1-(q1-q0)*rng.uniform(.0, .12)
        for a, b in ((q0, cut0), (cut1, q1)):
            qs = np.linspace(a, b, 5)
            p = [P_(s, q, -.7) for q in qs]
            e, d = (4, 3) if a == q0 else (0, 1)
            bend = rng.uniform(-1.2, 1.2, 3)
            p[e], p[d] = p[e]+bend, p[d]+bend*.3
            if min(np.linalg.norm(v-u) for u, v in zip(p, p[1:])) > .1:
                out.join(P.tube(p, .30, "bare" if i % 2 else "darkmetal", 7))
    for t in (.08, .2, .33):
        a, b = P_(s0, q0+(q1-q0)*t, -.8), P_(s0+rng.uniform(7, 22), q0+(q1-q0)*t, -.8)
        out.join(O.beam(a, b+rng.uniform(-1, 1, 3), .45, "darkmetal"))
    tear, n = np.random.default_rng(61), 46 if fine() else 16    # its own dice, so that nothing else in the wreck moves
    for i in range(n):                                           # torn lip
        t = rng.random()
        k = i % 4
        s, q = [(s0+(s1-s0)*t, q0), (s0+(s1-s0)*t, q1), (s0, q0+(q1-q0)*t), (s1, q0+(q1-q0)*t)][k]
        ds, dq = [(0, 1), (0, -1), (1, 0), (-1, 0)][k]
        if k == 3 and Q(-30, HANGAR[3]+1.5, True) < q < Q(-30, HANGAR[2]-.7, True):
            continue                                             # that is the open doorway: no plate there to be torn
        w, ln = rng.uniform(1.0, 2.8), rng.uniform(1.2, 4.6)
        w, ln, lean, curl = w*tear.choice((.4, .7, 1.1, 1.9)), ln*tear.choice((.25, .5, .9, 1.5)), tear.uniform(-1.3, 1.3), tear.uniform(-1, 2.2)    # even ones look like teeth from afar
        per = HULL.perimeter(s)
        a = P_(s-(w if ds == 0 else 0), q-(w/per if dq == 0 else 0))
        b = P_(s+(w if ds == 0 else 0), q+(w/per if dq == 0 else 0))
        c = P_(s+ds*ln+(lean*w if ds == 0 else 0), q+dq*ln/per+(lean*w/per if dq == 0 else 0), rng.uniform(-1.4, 1.8)+curl*min(1, ln/2))
        n_ = np.cross(b-a, c-a)
        n_ *= .13/max(1e-6, np.linalg.norm(n_))
        m, e = np.array([a, b, c]), (a+b)*.5+(c-(a+b)*.5)*.62+n_*rng.uniform(2, 5)
        v = [m[0]-n_, m[1]-n_, e+(m[1]-m[0])*.17-n_, m[2]-n_, e-(m[1]-m[0])*.17-n_]
        v += [q+2*n_ for q in v]                                 # a bent tongue of plate, as thick as armour is
        f = [(0, 1, 2, 4), (4, 2, 3), (9, 7, 6, 5), (8, 7, 9)]+[(k, 5+k, 5+(k+1) % 5, (k+1) % 5) for k in range(5)]
        out.join(Mesh().add([tuple(map(float, q)) for q in v], [q[::-1] for q in f] if i % 2 else f, (pal("#5C5954", .8, .2), pal("#3A3836", .85, .1), pal("#2A2826", .9))[i % 3]))    # dull, or a flat one flashes white in the Sun
    for z, x0, k in ((-3.3, -44, 0), (.6, -43, 1), (4.2, -39, 2)):  # broken decks above the hangar
        y0, y1 = s0-ORIGIN, s1-ORIGIN
        edge = [(x0+rng.uniform(1.0, 6.5), y) for y in np.linspace(y1, y0, 9)]
        v = [(-30, y0), (-30, y1)]+edge
        out.join(P.slab(v, z-.25, z, "darkmetal"))
        for y in np.linspace(y0+2, y1-2, 6):
            out.join(P.rod((-31, y, z-.6), (-37+rng.uniform(-3, 2), y+rng.uniform(-1, 1), z-.6+rng.uniform(-1.4, .3)), .12, (O.RED, "bare", O.YELLOW)[k], 6))
    x = -30.2
    out.add([(x, s0-ORIGIN, -3.3), (x, s1-ORIGIN, -3.3), (x, s1-ORIGIN, 11), (x, s0-ORIGIN, 11)], [(3, 2, 1, 0)], "darkmetal")
    for y, f in ((s0-ORIGIN, 1), (s1-ORIGIN, -1)):
        out.add([(x, y, -3.3), (-45, y, -3.3), (-42, y, 6), (x, y, 10)], [(0, 1, 2, 3)[::f]], "darkmetal")
    lit = ship.part("windows_breach")
    for z in (-1.2, 2.6):                                        # cabins cut open, lamps still burning
        windows(lit, [(x+.0, s1-ORIGIN, z), (x, s0-ORIGIN, z), (x, s0-ORIGIN, z+1), (x, s1-ORIGIN, z+1)], (.5,), 5, (1.4, .9), .3, int(z*10)+20)
    drift = ship.part("plates_adrift")
    for i in range(26 if fine() else 12):                        # plates adrift
        w, l = rng.uniform(1.5, 6), rng.uniform(1.5, 7)
        p = np.array([-52-rng.exponential(13), rng.uniform(-85, 20), rng.uniform(-24, 22)])
        m = torn_plate(w, l, ("armour", "armourdark", "bare")[i % 3], i).moved(chain(T(*p), rot(rng.normal(size=3), rng.uniform(0, 360))))
        (ship.part(f"plate_adrift_{i+1}") if i < 6 else drift).join(m)
        if i < 6:
            ship.mark(f"loose_plate_{i+1}", tuple(p))
    for i in range(0 if not fine() else 34):
        a = np.array([-47-rng.exponential(7), rng.uniform(-70, 0), rng.uniform(-20, 12)])
        drift.join(O.beam(a, a+rng.normal(size=3)*rng.uniform(.5, 2), .12, ("bare", "darkmetal", O.RIB)[i % 3]))
    ship.mark("breach", (-42, -44, -14))


def torn_plate(w, l, mat, seed):
    """Armour plate blown off the hull: bolted edges on two sides, ripped and burnt ones on the others, its loose end bent, ribs behind."""
    rng = np.random.default_rng(900+seed)                        # its own dice: where the plates drift stays as it was
    n, rim = (4 if fine() else 2), []
    for (ax, ay), (bx, by), rip in (((-1, -1), (1, -1), 0), ((1, -1), (1, 1), 1), ((1, 1), (-1, 1), 1), ((-1, 1), (-1, -1), seed % 2)):
        for k in range(n):
            t = k/n
            q = 1-(rng.uniform(.0, .22) if rip else 0)
            rim.append(((ax+(bx-ax)*t)*q*w/2, (ay+(by-ay)*t)*q*l/2, rip))
    bend = lambda x, y: rng_bend*max(0.0, (x/w+y/l))**2
    rng_bend = float(rng.uniform(-.9, 1.3))*min(w, l)*.5
    m, k, burnt = Mesh(), len(rim), pal("#3A3836", .85, .1)
    for z, way in ((.12, 1), (-.12, -1)):
        edge = [(x, y, z+bend(x, y)) for x, y, _ in rim]
        inner = [(x*.80, y*.80, z+bend(x*.80, y*.80)) for x, y, _ in rim]
        v = edge+inner+[(0, 0, z)]
        for i in range(k):
            j = (i+1) % k
            m.add(v, [(i, j, k+j, k+i)[::way]], burnt if rim[i][2] or rim[j][2] else mat if way > 0 else "darkmetal")
            m.add(v, [(k+i, k+j, 2*k)[::way]], mat if way > 0 else "darkmetal")
    top, low = ([(x, y, z+bend(x, y)) for x, y, _ in rim] for z in (.12, -.12))
    m.add(low+top, [(i, (i+1) % k, k+(i+1) % k, k+i) for i in range(k)], burnt)
    if fine():
        for e in (-.24, .18):                                    # what it was bolted to
            m.join(P.box(w*.62, .14, .26, O.DGREY, 0, (-w*.10, e*l, -.24)))
    return m


def far(ship):
    """Fewer surfaces from far off: what never moves joins the hull at lod 1, and small moving parts at lod 2."""
    still = ("plate", "windows_", "tail_") + (("panel_", "rudder_", "door_port_lock") if detail() > 1 else ())
    by = {p.name: p for p in ship.parts}
    for p in list(ship.parts):
        if p.where != "outside" or p is ship.outside:
            continue
        to = ship.outside if p.name.startswith(still) else by.get(p.name[:-5]) if detail() > 1 and p.name.endswith("_guns") else None
        if to is not None:
            to.join(p.at(*np.subtract(p.pivot, to.pivot)))
            ship.parts.remove(p)


def build(wreck=False):
    set_round(.6)
    ship = Ship("patience_wreck" if wreck else "patience", "Ostrell Heavy", LENGTH, GROUND, flies=("vtol",))
    armour(ship, wreck)
    stern(ship, wreck)
    legs_and_lift(ship)
    tower(ship, wreck)
    hollow(ship)
    tails(ship, wreck)
    guns(ship)
    hangar_doors(ship, wreck)
    details(ship, wreck)
    if wreck:
        damage(ship)
    set_round(.54)                                               # eighteen rooms full of pipes
    crew.fit(ship, wreck)
    if detail():
        far(ship)
    return ship
