"""Rooms that fit inside a Hull: floors, ceilings, linings, partitions and sliding doors,
with the boxes people bump into made at the same time."""
import numpy as np
from .mesh import Mesh, fine
from . import prims as P
from .mats import GREY


def _hw(hull, s, z, inset):
    return max(.05, hull.half_width(s, z, inset))


def floor(hull, s0, s1, z, inset, mat, faces_up=True, hole=None, step=.6, xs=None):
    """Flat sheet cut to the hull's width at height z. hole: (s0, s1, x0, x1). xs: limit (x0, x1)."""
    m = Mesh()
    ss = hull.lines(step, hole[:2] if hole else (), s0, s1)
    for a, b in zip(ss, ss[1:]):
        wa, wb = _hw(hull, a, z, inset), _hw(hull, b, z, inset)
        mid = (a+b)/2
        cuts = [(-wa, wa, -wb, wb)]
        if hole and hole[0]-1e-6 < mid < hole[1]+1e-6:
            cuts = [(-wa, hole[2], -wb, hole[2]), (hole[3], wa, hole[3], wb)]
        for x0, x1, x2, x3 in cuts:
            if xs:
                x0, x2, x1, x3 = max(x0, xs[0]), max(x2, xs[0]), min(x1, xs[1]), min(x3, xs[1])
            if x1-x0 > .01:
                v = [(x0, a-hull.o, z), (x1, a-hull.o, z), (x3, b-hull.o, z), (x2, b-hull.o, z)]
                m.add(v, [(0, 1, 2, 3) if faces_up else (3, 2, 1, 0)], mat)
    return m


def wall(hull, s, z0, z1, inset, mat, doors=(), forward=True, rows=8):
    """Sheet across the hull at s, facing the nose if forward. doors: (x, width, height above z0)."""
    m = Mesh()
    zs = sorted({round(float(z), 4) for z in list(np.linspace(z0, z1, rows+1))+[z0+d[2] for d in doors]})
    y = s-hull.o
    for a, b in zip(zs, zs[1:]):
        wa, wb = _hw(hull, s, a, inset), _hw(hull, s, b, inset)
        cuts, x, xb = [], -wa, -wb
        for dx, w, h in sorted(doors):
            if (a+b)/2 < z0+h:
                cuts.append((x, dx-w/2, xb, dx-w/2))
                x = xb = dx+w/2
        cuts.append((x, wa, xb, wb))
        for x0, x1, x2, x3 in cuts:
            v = [(x0, y, a), (x1, y, a), (x3, y, b), (x2, y, b)]
            m.add(v, [(3, 2, 1, 0) if forward else (0, 1, 2, 3)], mat)
    return m


def lining(hull, s0, s1, z0, z1, inset, mat, sides=(1, -1), holes=(), step=.6, rows=6):
    """Walls that follow the hull, seen from inside. holes: (s0, s1, q0, q1) as for Hull.skin."""
    m = Mesh()
    mid = (s0+s1)/2
    for side in sides:
        port = side < 0
        q0, q1 = sorted((hull.q_at(mid, z0, port), hull.q_at(mid, z1, port)))
        mine = [h for h in holes if (h[2]+h[3] > 1) == port]
        ss = hull.lines(step, [e for h in mine for e in h[:2]], s0, s1)
        qs = hull.lines((q1-q0)/rows, [q for h in mine for q in h[2:] if q0 < q < q1], q0, q1)
        m.join(hull.skin(ss, qs, mat, None, mine, out=-inset).flipped())
    return m


def room(ship, hull, name, label, s0, s1, z0, z1, deck, inset=.14, wall_mat="ribbed", floor_mat="deck",
         ceil_mat="lining", holes=(), floor_hole=None, ceil_hole=None, open_sides=(), side_solids=True):
    """A whole room between two partitions: sheets, solids and the record the game reads.
    holes are openings in the side walls; floor_hole / ceil_hole are (s0, s1, x0, x1)."""
    ins, y = ship.inside, lambda s: s-hull.o
    ins.join(floor(hull, s0, s1, z0, inset-.03, floor_mat, True, floor_hole))
    ins.join(floor(hull, s0, s1, z1, inset-.03, ceil_mat, False, ceil_hole))
    ins.join(lining(hull, s0, s1, z0, z1, inset, wall_mat, holes=holes))
    w = min(_hw(hull, s, z0+.3, inset) for s in (s0, (s0+s1)/2, s1))
    ship.room(name, label, (-w, y(s0), z0), (w, y(s1), z1), deck)
    W = 2*max(_hw(hull, s, z, 0) for s in (s0, s1) for z in (z0, z0+1))
    sheet(ship, (-W/2, s0-hull.o), (W/2, s1-hull.o), z0-.06, .12, "floor", _rect(hull, floor_hole))
    if side_solids:
        for side in (1, -1):
            # only doors break the wall you walk into; windows start higher up
            low = lambda h: min(hull.point(h[0], q)[2] for q in h[2:]) < z0+.5
            cuts = sorted(h[:2] for h in holes if (h[2]+h[3] > 1) == (side < 0) and low(h))
            edges = [s0]+[e for c in cuts for e in c]+[s1]
            for a, b in zip(edges[::2], edges[1::2]):
                n = max(1, round((b-a)/2.5))
                for i in range(n):
                    p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
                    for lo, hi in ((z0, z0+.9), (z0+.9, z1)):
                        in_ = min(_hw(hull, s, z, inset) for s in (p, q) for z in (lo+.02, min(hi, z0+1.75)))
                        ship.solid((side*(in_+.15), y((p+q)/2), (lo+hi)/2), (.3, q-p, hi-lo))


def _rect(hull, h):
    return h and ((h[2], h[0]-hull.o), (h[3], h[1]-hull.o))


def sheet(ship, lo, hi, z, thick, kind="floor", hole=None):
    """Solid floor from (x, y) lo to hi with an optional rectangular hole ((x0, y0), (x1, y1))."""
    if not hole:
        parts = [(lo, hi)]
    else:
        (hx0, hy0), (hx1, hy1) = hole
        parts = [(lo, (hi[0], hy0)), ((lo[0], hy1), hi), ((lo[0], hy0), (hx0, hy1)), ((hx1, hy0), (hi[0], hy1))]
    for (x0, y0), (x1, y1) in parts:
        if x1-x0 > .02 and y1-y0 > .02:
            ship.solid(((x0+x1)/2, (y0+y1)/2, z), (x1-x0, y1-y0, thick), kind=kind)


def partition(ship, hull, s, z0, z1, doors=(), inset=.14, thick=.1, mats=("lining", "lining")):
    """Wall across the ship. doors: dicts with name, x, w, h, joins and optional airtight, stripe,
    slide (+1 or -1), leaf (False for an open archway). mats: aft face, forward face."""
    y = s-hull.o
    holes = [(d["x"], d["w"], d["h"]) for d in doors]
    ship.inside.join(wall(hull, s-thick/2, z0, z1, inset-.03, mats[0], holes, False))
    ship.inside.join(wall(hull, s+thick/2, z0, z1, inset-.03, mats[1], holes, True))
    W = max(_hw(hull, s, z, 0) for z in (z0, (z0+z1)/2))
    x = -W
    for d in sorted(doors, key=lambda d: d["x"]):
        a, b, top = d["x"]-d["w"]/2, d["x"]+d["w"]/2, z0+d["h"]
        ship.solid(((x+a)/2, y, (z0+z1)/2), (a-x, thick, z1-z0))
        ship.solid((d["x"], y, (top+z1)/2), (d["w"], thick, max(.02, z1-top)))
        x = b
        bar = min(.09, (z1-top)*.9)
        ship.inside.join(P.door_frame(d["w"], d["h"], thick+.08, d.get("frame", GREY), bar).at(d["x"], y, z0))
        if d.get("leaf", True):
            leaf = ship.part(d["name"], (d["x"], y, z0), where="inside")
            leaf.join(P.door_leaf(d["w"]-.01, d["h"]-.01, stripe=d.get("stripe"), thick=thick*.5))
            ship.moves(leaf, d["name"], slide=d.get("slide", 1)*(d["w"]+.02), axis="x")
            ship.door(d["name"], (d["x"], y, z0), (d["w"], d["h"]), d["joins"], d.get("airtight", False))
            ship.solid((d["x"], y, z0+d["h"]/2), (d["w"], thick*.5, d["h"]), door=d["name"])
    ship.solid(((x+W)/2, y, (z0+z1)/2), (W-x, thick, z1-z0))
