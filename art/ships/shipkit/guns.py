"""Ship guns and the turrets that carry them.

    guns.turret(ship, "turret_1", (0, 1.5), "Pike Single", 4, "Dray")          on the roof, 1.5 m ahead of the origin
    guns.turret(ship, "turret_2", (0, -11), "Pike Single", 6, "Dray", "down")  under the belly
    guns.turret(ship, "guard_1", (21, 0), "Lash", 4, "Dray", "right")          on the side: at is (y, z)

name: the hardpoint in data/systems, with _ for spaces. gun and size: also from there (size of the mount).
A turret sits in a low fairing on the skin and needs no hole in the hull: call it after the hull has been added to
ship.outside, and it finds the skin by itself. Folded, it is flush with the fairing and its barrel lies aft in a slot.
"""
import math
import numpy as np
from .mesh import Mesh, T, chain, detail, fine, rot
from . import prims as P
from .mats import BLACK, COPPER, DARK, GREY, STEEL, YELLOW, pal

BONE, BRASS, WALNUT = pal("#B4AF9C", .5), pal("#B08D4C", .35, .8), pal("#5B3322", .35)
AMBER, INK = pal("#D9912B", .5), pal("#1D1C1B", .7)

# fairing, drum, lid, corners round the fairing (few for makers who bolt plates together)
STYLE = {
    "Dray": (pal("#D8D2C6", .5), pal("#E4DDD2", .5), pal("#1F4A38", .4), 40),
    "Reefwright": (pal("#8F8B7C", .55), BONE, pal("#4B5553", .45), 40),
    "Calloway": (pal("#E9E4DA", .3), pal("#E9E4DA", .3), pal("#7A4528", .3, .6), 48),
    "Halloran": (pal("#D9DBDC", .35), pal("#2A2B2D", .4), pal("#C43A2A", .4), 36),
    "Patchwork": (pal("#7D7A70", .7), pal("#8F5A3A", .7), pal("#4E6470", .65), 14),
    "Harrow": (pal("#5B5A55", .7), pal("#C08A2C", .6), pal("#3A3A38", .7), 10),
}

FAIRING, RISE, TILT = .86, .74, .20                       # in drum radii: height, how far it comes up, trunnion below the lid


def _bar(y0, y1, r, mat, n=12, x=0.0, z=0.0, r1=None):
    """Round bar pointing aft, from y0 to y1 behind the trunnion."""
    return P.cyl(r, y1-y0, mat, n, r1).turned("x", 90).at(x, -y0, z)


def _breech(mat=GREY, w=.40):
    return P.box(w, 1.24, .34, mat, .04, (0, -.18, 0))


def cannon(sleeve, barrel=DARK, brake=STEEL):
    m = _breech().join(P.box(.26, .84, .24, sleeve, .04, (0, -1.20, 0))).join(_bar(1.5, 2.8, .06, barrel))
    if detail() < 2:
        m.join(_bar(2.54, 2.9, .096, brake))
    if fine():
        for y in (2.62, 2.72, 2.82):
            m.join(P.box(.204, .036, .06, BLACK, 0, (0, -y, 0)))
        for x in (-.09, .09):
            m.join(_bar(.76, 2.04, .026, STEEL, 8, x, -.11))
        m.join(P.box(.22, .06, .18, DARK, .01, (0, -2.06, -.04)))
    return m, 2.9


def quill():
    """Reefwright beam: a grown spine, thick at the root, with copper round it."""
    m = _breech(pal("#56605E", .5)).join(_bar(.7, 2.85, .15, BONE, 16, r1=.045))
    if detail() < 2:
        for i in range(6 if fine() else 3):
            y = .95+.28*i*(1 if fine() else 2)
            m.join(_bar(y, y+.07, .165-.05*(y-.7)/2.15*2, COPPER, 14))
        m.join(_bar(2.8, 2.9, .06, COPPER, 12))
    return m, 2.9


def rotary(n, barrel, ring, length=2.7, r=.034, mixed=False):
    m = _breech().join(P.box(.30, .5, .30, ring, .04, (0, -1.0, 0)))
    if detail() == 2:
        return m.join(_bar(1.2, length, .11, barrel, 8)), length
    for i in range(n if fine() else 3):
        t = 2*math.pi*(i+.5)/(n if fine() else 3)
        m.join(_bar(1.2, length-(.12 if mixed and i == 1 else 0), r, STEEL if mixed and i % 2 else barrel, 8, .085*math.cos(t), .085*math.sin(t)))
    for y in (1.28, 1.9, length-.2):
        m.join(_bar(y, y+.08, .135, ring, 14))
    return m, length


def scatter():
    """Harrow Gravel: four short fat tubes in a block."""
    m = _breech(DARK).join(P.box(.40, .7, .36, AMBER, .03, (0, -1.1, 0)))
    for x in (-.095, .095):
        for z in (-.085, .085):
            m.join(_bar(1.4, 2.1, .078, DARK, 12, x, z))
            if fine():
                m.join(_bar(2.09, 2.102, .06, INK, 12, x, z))
    if detail() < 2:
        m.join(P.box(.42, .08, .38, STEEL, .01, (0, -1.85, 0)))
    return m, 2.1


def rail(rails, clamp, body, length, w=.10):
    """Two bars with a gap between them that throws whatever is in it."""
    m = _breech(body)
    for z in (-.085, .085):
        m.join(P.box(w*1.5, length-.6, w, rails, .012, (0, -(.6+length)/2, z)))
    if detail() < 2:
        k = 7 if fine() else 4
        for i in range(k):
            y = .85+(length-1.0)*i/(k-1)
            m.join(P.box(.23, .09, .33, clamp, .02, (0, -y, 0)))
    if fine():
        m.join(_bar(.6, length-.1, .022, COPPER, 8, .1, 0))
    return m, length


GUNS = {
    "Pike Single": lambda: cannon(pal("#E4DDD2", .5)),
    "Pattern 20": lambda: cannon(GREY),
    "Hush": lambda: cannon(BONE, pal("#4B5553", .45), COPPER),
    "Quill": quill,
    "Lash": lambda: rotary(3, pal("#C9CDD0", .3, .8), pal("#C43A2A", .4)),
    "Mender": lambda: rotary(4, DARK, pal("#8F5A3A", .7), 2.5, mixed=True),
    "Pattern 60": lambda: rotary(6, DARK, GREY),
    "Gravel": scatter,
    "Static": scatter,
    "Torch": lambda: cannon(AMBER, STEEL, COPPER),
    "Bolt Driver": lambda: rail(STEEL, AMBER, DARK, 3.3),
    "Fine Line": lambda: rail(pal("#E9E4DA", .3), BRASS, WALNUT, 3.2, .07),
}


def skin_at(mesh, at, way, spread, frame=None):
    """How far out along `way` the mesh reaches within a square of half-width spread round `at`: (lowest, highest) of 25 rays.
    way is along an axis; with a frame (4x4), at and way are in that frame."""
    v = np.asarray(mesh.v, float)
    if frame is not None:
        v = v @ frame[:3, :3]
    a = int(np.argmax(np.abs(way)))
    o = [k for k in range(3) if k != a]
    tri = np.array([(f[0][0], f[0][i], f[0][i+1]) for f in mesh.f for i in range(1, len(f[0])-1)])
    p = v[tri]
    q = np.asarray(at, float)[o]
    near = np.all(p[:, :, o].min(1) <= q+spread, 1) & np.all(p[:, :, o].max(1) >= q-spread, 1)
    p = p[near]
    A, B, C = (p[:, k][:, o] for k in range(3))
    den = (B[:, 1]-C[:, 1])*(A[:, 0]-C[:, 0])+(C[:, 0]-B[:, 0])*(A[:, 1]-C[:, 1])
    ok = np.abs(den) > 1e-9
    p, A, B, C, den = p[ok], A[ok], B[ok], C[ok], den[ok]
    out = []
    for dx in np.linspace(-spread, spread, 5):
        for dy in np.linspace(-spread, spread, 5):
            x, y = q[0]+dx, q[1]+dy
            s = ((B[:, 1]-C[:, 1])*(x-C[:, 0])+(C[:, 0]-B[:, 0])*(y-C[:, 1]))/den
            t = ((C[:, 1]-A[:, 1])*(x-C[:, 0])+(A[:, 0]-C[:, 0])*(y-C[:, 1]))/den
            k = (s > -1e-6) & (t > -1e-6) & (s+t < 1+1e-6)
            if k.any():
                out.append(float(np.max((s[k]*p[k, 0, a]+t[k]*p[k, 1, a]+(1-s[k]-t[k])*p[k, 2, a])*np.sign(way[a]))))
    if not out:
        raise ValueError(f"no hull at {tuple(at)} for a turret")
    return min(out), max(out)


def _keyhole(slot, n):
    a = math.degrees(math.asin(.22/1.08))
    ring = [(1.08*math.cos(t), 1.08*math.sin(t)) for t in np.radians(np.linspace(-90+a, 270-a, n))]
    return ring+[(-.22, -slot), (.22, -slot)]


def _fairing(slot, n, top, h, sink):
    """Low teardrop with a keyhole recess in it, the wide end forward."""
    m = Mesh()
    n = {0: n, 1: max(10, n//2), 2: 10}[detail()]
    t = np.linspace(0, 2*math.pi, n, endpoint=False)+math.pi/n
    aft = slot+.45
    plan = [(1.62*math.cos(a)*(1-.40*max(0, -math.sin(a))**2), 1.95*math.sin(a) if math.sin(a) > 0 else aft*math.sin(a)) for a in t]
    # skirt inside the hull, foot, shoulder, top
    rows = [(1.06, -sink), (1.0, .10), (.90, h*.86), (.84, h)]
    for k, z in rows:
        m.v += [(x*k, y*k+(.0 if y > 0 else 0), z) for x, y in plan]
    for r in range(len(rows)-1):
        m.f += [((r*n+i, r*n+(i+1) % n, (r+1)*n+(i+1) % n, (r+1)*n+i), top, n > 20, None) for i in range(n)]
    edge = [(x*.84, y*.84) for x, y in plan]
    if detail() == 2:
        return m.join(P.sheet(edge, [], h, top))
    key = _keyhole(slot, 28 if fine() else 12)
    m.join(P.sheet(edge, [key], h, top)).join(P.sheet(key, [], .02, INK))
    k = len(key)
    v = [(x, y, z) for z in (.02, h) for x, y in key]
    m.join(Mesh().add(v, [(i, k+i, k+(i+1) % k, (i+1) % k) for i in range(k)], DARK))
    if fine():
        for x in (-.36, .36):                             # keep clear of the barrel
            m.join(P.box(.06, slot*.55, .008, YELLOW, 0, (x, -slot*.55-.5, h+.004)))
    return m


_FEET = {}                                              # of the finest model, which build.py makes first


def turret(ship, name, at, gun, size, maker, side="up", scale=1.0, low=-7, uneven=False):
    """A turret with its gun, aimed by the game. at: (x, y) on the roof or belly, (y, z) on the flanks.
    side: roof "up", belly "down", flank "right" or "left", or for a sloping flank its angle from the roof in degrees
    towards starboard (100 leans a little down). scale: 1 fits a 40 m ship.
    uneven: stand on the highest thing underneath, on a plinth that reaches down to the lowest."""
    fair, drum, lid, corners = STYLE[maker]
    R = .125*size*scale
    turn = {"up": 0, "right": 90, "down": 180, "left": 270}.get(side, side)
    F = rot("y", turn)
    up = np.round(F[:3, 2], 6)
    spot = np.array([at[0], at[1], 0.0]) if side in ("up", "down") else np.array([0.0, at[0], at[1]])
    here = F[:3, :3].T @ spot                              # x and y across the skin, z out of it
    out = np.array([0, 0, 1.0])
    lo, hi = skin_at(ship.outside, here, out, 1.3*R, F)
    ends = [skin_at(ship.outside, here+np.array([0, dy*R, 0]), out, .5*R, F) for dy in (1.4, -2.6)]
    lo, hi = min(lo, *(e[0] for e in ends)), max(hi, *(e[1] for e in ends))
    foot = round(hi-.12*R, 3)
    if detail():                                           # stands where it does in the finest model, though the skin here is coarser
        foot = _FEET.get((ship.name, name), foot)
    else:
        _FEET[ship.name, name] = foot
    if hi-lo > 1.6*R and not uneven:
        raise ValueError(f"{name}: the skin under it changes by {hi-lo:.2f} m, find a flatter place")
    mesh, reach = GUNS[gun]()
    slot = reach+.14
    h = FAIRING
    K = np.diag([R, R, R, 1.0])
    base = F[:3, :3] @ np.array([here[0], here[1], foot])
    ship.outside.join(_fairing(slot, corners, fair, h, (hi-lo)/R+.25).moved(chain(T(*base), F, K)))
    if detail() == 2:
        return
    top = tuple(base+up*h*R)
    cut = chain(F, K)
    a = ship.part(name, top)
    a.join(P.cyl(1.05, .12, DARK, 36 if fine() else 16).at(z=-h+.04).moved(cut))
    ship.moves(a, name, slide=RISE*R, axis=tuple(up))
    b = ship.part(name+"_turn", top, a.name)
    wide = .27
    arc = lambda r, w: [(r*math.cos(t), r*math.sin(t)) for t in np.linspace(-math.acos(w/r), math.acos(w/r), 22 if fine() else 9)]
    body = Mesh()
    for flip in (0, 180):
        half = P.slab(arc(1.0, wide), -h+.16, -.06, drum).join(P.slab(arc(.94, wide), -.06, 0, lid))
        if fine():
            half.join(P.box(.04, .6, .44, DARK, .008, (wide-.01, .04, -.27)))
            half.join(P.box(.24, .4, .02, drum, .006, (wide+.26, .06, .004)))
            for y in (-.12, .24):
                half.join(P.cyl(.025, .02, STEEL, 6).at(wide+.26, y, .01))
        body.join(half.turned("z", flip))
    sight = P.box(.26, .10, .26, DARK, .02, (0, -.99, -.28)).join(P.box(.18, .012, .16, "glass", 0, (0, -1.043, -.28)))
    body.join(sight.turned("z", 38))                      # faces out from the middle, inside the recess whichever way it turns
    b.join(body.moved(cut))
    pivot = tuple(base+up*(h-TILT)*R)
    c = ship.part(name+"_gun", pivot, b.name)
    c.join(mesh.moved(cut))
    ship.turret(name, b, c, reach*R, rest=(0, -1, 0), up=tuple(up), low=low, high=90)
