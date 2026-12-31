"""Straight-walled decks for a ship far bigger than its rooms: rooms, doors, stairs and what stands in them.

Rooms are boxes that share walls. List every door first, then the rooms: a room cuts its own walls for
any door on its edge. Coordinates are build axes in metres.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.mats import STEEL, pal
from shipkit.ship import game
from stoat import ostrell as O

WALL = .1                                                        # half the thickness of a shared wall
PIPE = [pal("#9A2F22", .5), "bare", "darkmetal", pal("#B8923A", .5)]


def grid(us, vs, holes):
    """Cells of a rectangle left after cutting holes (u0, v0, u1, v1), joined along u where possible."""
    us = sorted({round(u, 4) for u in list(us)+[h[i] for h in holes for i in (0, 2)] if us[0]-1e-6 <= u <= us[1]+1e-6})
    vs = sorted({round(v, 4) for v in list(vs)+[h[i] for h in holes for i in (1, 3)] if vs[0]-1e-6 <= v <= vs[1]+1e-6})
    out = []
    for v0, v1 in zip(vs, vs[1:]):
        run = None
        for u0, u1 in zip(us, us[1:]):
            um, vm = (u0+u1)/2, (v0+v1)/2
            if any(h[0] < um < h[2] and h[1] < vm < h[3] for h in holes):
                if run:
                    out.append((*run, v0, v1))
                run = None
            else:
                run = (run[0], u1) if run else (u0, u1)
        if run:
            out.append((*run, v0, v1))
    return out                                                   # (u0, u1, v0, v1)


class Decks:
    def __init__(self, ship):
        self.ship, self.ins, self.doors = ship, ship.inside, []

    def door(self, name, x, y, z, normal, w, h, joins, airtight=False, leaf=True, slide=1):
        self.doors.append(dict(name=name, x=x, y=y, z=z, n=normal, w=w, h=h, joins=joins, airtight=airtight, leaf=leaf, slide=slide))

    def hang_doors(self):
        ship = self.ship
        for d in self.doors:
            turn = rot("z", 90 if d["n"] == "x" else 0)
            at = (d["x"], d["y"], d["z"])
            ax = "y" if d["n"] == "x" else "x"
            size = lambda w, t, h: (t, w, h) if d["n"] == "x" else (w, t, h)
            col = O.ORANGE if d["airtight"] else O.RIB
            self.ins.join(P.door_frame(d["w"], d["h"], .34, col).moved(chain(T(*at), turn)))
            self.ins.join(P.box(d["w"], .5, .014, O.YELLOW, 0, (0, 0, .007)).moved(chain(T(*at), turn)))
            ship.solid((d["x"], d["y"], d["z"]-.1), size(d["w"], .3, .2), kind="floor")
            if d["leaf"]:
                leaf = ship.part(d["name"], at, where="inside")
                leaf.join(P.door_leaf(d["w"]-.01, d["h"]-.01, "sage", O.YELLOW, .07).moved(turn))
                ship.moves(leaf, d["name"], slide=d["slide"]*(d["w"]+.02), axis=ax)
                ship.solid((d["x"], d["y"], d["z"]+d["h"]/2), size(d["w"], .07, d["h"]), door=d["name"])
                ship.door(d["name"], at, (d["w"], d["h"]), d["joins"], d["airtight"])

    def room(self, name, label, x0, x1, y0, y1, z0, z1, deck, wall="panelgrey", floor="deckdark", ceil="darkmetal",
             windows=(), openings=(), floor_holes=(), ceil_holes=(), lamps=(1, 2), energy=1.0, lean=(), walk=(),
             posts=2.0, pipes=True, lamp=True, reach=7.0, floors=True, record=True, dado="sage", bare=()):
        """windows, openings: (side, a0, a1, z0, z1); side is x-, x+, y- or y+. holes: (x0, y0, x1, y1).
        bare: (side, a0, a1) stretches of wall kept free of posts. lean: sides whose upper half slopes in, the Ostrell way. walk: (x0, x1, y0, y1) slatted strips."""
        ins, ship = self.ins, self.ship
        if record:
            ship.room(name, label, (x0, y0, z0), (x1, y1, z1), deck)
        for side in ("x-", "x+", "y-", "y+"):
            axis, s = side[0], (1 if side[1] == "+" else -1)
            line = {"x-": x0, "x+": x1, "y-": y0, "y+": y1}[side]
            a0, a1 = (y0, y1) if axis == "x" else (x0, x1)
            doors = [(d[o]-d["w"]/2, d["z"], d[o]+d["w"]/2, d["z"]+d["h"]) for d in self.doors for o in ("y" if axis == "x" else "x",)
                     if d["n"] == axis and abs(d[axis]-line) < .15 and a0 < d[o] < a1 and z0-.01 <= d["z"] < z1]
            wins = [(w[1], w[3], w[2], w[4]) for w in windows if w[0] == side]
            opens = [(w[1], w[3], w[2], w[4]) for w in openings if w[0] == side]
            face = line-s*WALL
            pt = lambda a, z, d=0.0: (face-s*d, a, z) if axis == "x" else (a, face-s*d, z)
            ccw = (s > 0) == (axis == "x")                       # winding that faces the room
            for u0, u1, v0, v1 in grid((a0, a1), (z0, z1), doors+wins+opens):
                p = [pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)]
                ins.add(p[::-1] if ccw else p, [(0, 1, 2, 3)], wall)
            for u0, u1, v0, v1 in grid((a0, a1), (z0, z1), doors+opens):
                c = pt((u0+u1)/2, (v0+v1)/2, -WALL/2)
                ship.solid(c, (WALL, u1-u0, v1-v0) if axis == "x" else (u1-u0, WALL, v1-v0))
            for u0, v0, u1, v1 in wins:
                gl = [pt(u0, v0, -WALL), pt(u1, v0, -WALL), pt(u1, v1, -WALL), pt(u0, v1, -WALL)]
                ins.add(gl[::-1] if ccw else gl, [(0, 1, 2, 3)], "glassclear")
                n = max(1, round((u1-u0)/1.5))
                bar = lambda a, b: ins.join(O.beam(a, b, .09, O.DGREY, .24))
                bar(pt(u0, v0, -WALL), pt(u1, v0, -WALL))
                bar(pt(u0, v1, -WALL), pt(u1, v1, -WALL))
                for i in range(n+1):
                    a = u0+(u1-u0)*i/n
                    bar(pt(a, v0, -WALL), pt(a, v1, -WALL))
            busy = [(b[0]-.2, b[2]+.2) for b in doors+opens]
            clear = lambda a: not any(p < a < q for p, q in busy)
            edges = sorted([a0]+[v for b in busy for v in b]+[a1])
            runs = [(max(a0, p), min(a1, q)) for p, q in zip(edges, edges[1:]) if q-p > .5 and clear((p+q)/2)]
            if side in lean:
                k, dep = z0+1.5, min(.6, (z1-z0-1.5)*.42)
                for p0, p1 in runs:
                    q = [pt(p0, k, .01), pt(p1, k, .01), pt(p1, z1, dep), pt(p0, z1, dep)]
                    ins.add(q[::-1] if ccw else q, [(0, 1, 2, 3)], wall)
                    for a in (p0, p1):                           # close the ends of the slope
                        ins.add([pt(a, k, .01), pt(a, z1, dep), pt(a, z1, 0)], [(0, 1, 2), (2, 1, 0)], O.RIB)
                    n = max(1, round((p1-p0)/posts))
                    for i in range(n+1):
                        a = min(max(p0+(p1-p0)*i/n, p0+.06), p1-.06)
                        ins.join(O.beam(pt(a, z0, .05), pt(a, k, .05), .12, O.RIB, .12))
                        ins.join(O.beam(pt(a, k, .05), pt(a, z1, dep+.05), .12, O.RIB, .12))
            elif posts and fine():
                for p0, p1 in runs:
                    n = max(1, round((p1-p0)/posts))
                    for i in range(n+1):
                        a = min(max(p0+(p1-p0)*i/n, p0+.05), p1-.05)
                        if not any(w[0]-.05 < a < w[2]+.05 for w in wins) and not any(b[0] == side and b[1] < a < b[2] for b in bare):
                            ins.join(O.beam(pt(a, z0, .03), pt(a, z1, .03), .1, O.RIB, .08))
            for p0, p1 in runs:                                  # dark skirting, painted lower wall, orange line
                if dado:
                    q = [pt(p0, z0+.1, .012), pt(p1, z0+.1, .012), pt(p1, z0+1.12, .012), pt(p0, z0+1.12, .012)]
                    ins.add(q[::-1] if ccw else q, [(0, 1, 2, 3)], dado)
                    ins.join(O.beam(pt(p0, z0+1.15, .01), pt(p1, z0+1.15, .01), .05, O.ORANGE, .02))
                ins.join(O.beam(pt(p0, z0+.06, .02), pt(p1, z0+.06, .02), .1, O.BLACK, .05))
        if floors:
            for u0, u1, v0, v1 in grid((x0, x1), (y0, y1), floor_holes):
                ins.add([(u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0)], [(0, 1, 2, 3)], floor)
                ship.solid(((u0+u1)/2, (v0+v1)/2, z0-.1), (u1-u0+.04, v1-v0+.04, .2), kind="floor")
        for u0, u1, v0, v1 in grid((x0, x1), (y0, y1), ceil_holes):
            ins.add([(u0, v1, z1), (u1, v1, z1), (u1, v0, z1), (u0, v0, z1)], [(0, 1, 2, 3)], ceil)
        for u0, u1, v0, v1 in walk:
            ins.join(P.box(u1-u0, v1-v0, .02, "grate", 0, ((u0+u1)/2, (v0+v1)/2, z0+.01)))
        nx, ny = lamps
        for i in range(nx):
            for j in range(ny):
                x, y = x0+(x1-x0)*(i+.5)/nx, y0+(y1-y0)*(j+.5)/ny
                if any(h[0] < x < h[2] and h[1] < y < h[3] for h in ceil_holes):
                    continue
                if lamp:
                    O.square_lamp(ship, f"light_{name}_{i+1}_{j+1}", x, y, z1, energy*3.6, reach)
        if pipes and fine() and y1-y0 > 2:
            for j, m in enumerate(PIPE):
                x = x0+(x1-x0)*.27+j*.16
                if not any(h[0]-.1 < x < h[2]+.1 for h in ceil_holes):
                    ins.join(P.rod((x, y0+.12, z1-.09), (x, y1-.12, z1-.09), (.05, .03, .06, .022)[j], m, 8))

    # -------------------------------------------------------------- ways up and down
    def flight(self, x, ya, yb, z, rise, w=1.3, n=9):
        """Open stair from (x, ya, z) to (x, yb, z+rise)."""
        d = (yb-ya)/n
        for i in range(n):
            y, h = ya+d*(i+.5), z+rise*(i+1)/n
            self.ins.join(P.box(w, abs(d)*1.08, .04, "grate", 0, (x, y, h-.02)))
            self.ins.join(P.box(w, .03, .05, O.YELLOW, 0, (x, y-math.copysign(abs(d)*.5, d), h-.025)))
            self.ship.solid((x, y, h-.06), (w, abs(d), .12), kind="ramp")
        for e in (-1, 1):
            a, b = (x+e*(w/2+.03), ya, z), (x+e*(w/2+.03), yb, z+rise)
            self.ins.join(O.beam(np.add(a, (0, 0, -.02)), np.add(b, (0, 0, -.02)), .05, O.DGREY, .26))
            self.ins.join(P.rod(np.add(a, (0, 0, .98)), np.add(b, (0, 0, .98)), .02, O.ORANGE, 8))
            for t in (.03, .5, .97):
                p = np.add(a, np.subtract(b, a)*t)
                self.ins.join(P.rod(p, p+(0, 0, .98), .016, O.ORANGE, 6))

    def rail(self, *pts, z):
        """Guard rail through (x, y) points on a floor, with a box you cannot walk through."""
        for a, b in zip(pts, pts[1:]):
            a, b = np.array([*a, z]), np.array([*b, z])
            for h in (.5, 1.0):
                self.ins.join(P.rod(a+(0, 0, h), b+(0, 0, h), .02, O.ORANGE, 8))
            n = max(1, round(np.linalg.norm(b-a)/1.2))
            for i in range(n+1):
                p = a+(b-a)*i/n
                self.ins.join(P.rod(p, p+(0, 0, 1), .02, O.ORANGE, 6))
            s = np.abs(b-a)+(.05, .05, 0)
            self.ship.solid((a+b)/2+(0, 0, .5), (s[0], s[1], 1.0), kind="furniture")

    def lift(self, name, x0, x1, y0, y1, stops):
        """A plate that slides up a shaft. stops: floor heights, lowest first."""
        x, y, z = (x0+x1)/2, (y0+y1)/2, stops[0]
        p = self.ship.part(name, (x, y, z), where="inside")
        p.join(P.box(x1-x0-.1, y1-y0-.1, .08, "grate", 0, (0, 0, .04)))
        for e in (-1, 1):
            p.join(P.box(x1-x0-.1, .06, .1, O.YELLOW, .01, (0, e*(y1-y0-.12)/2, .05)))
        p.join(P.rail([(-(x1-x0)/2+.12, (y1-y0)/2-.1, 1.05), ((x1-x0)/2-.12, (y1-y0)/2-.1, 1.05)], .02, O.YELLOW, True, .05))
        self.ship.moves(p, name, slide=stops[-1]-z, axis="z")
        self.ship.solid((x, y, z+.04), (x1-x0-.1, y1-y0-.1, .08), kind="floor")
        self.ship.data["lifts"].append({"name": name, "part": name, "group": name, "stops": [game((x, y, s)) for s in stops],
                                        "size": [round(x1-x0, 2), round(y1-y0, 2)]})
        top = stops[-1]+3
        for yy in (y0-.05, y1+.05):
            self.ins.join(P.box(.12, .1, top-z, "darkmetal", .01, (x1+.04, yy, (top+z)/2)))
        for i, s in enumerate(stops):
            self.ship.term(f"term_{name}_{i+1}", (x0-.15, y1+.25, s+1.2), "lift", (-1, 0, 0))
            self.ins.join(P.box(.12, .1, 1.25, O.DGREY, .01, (x0-.08, y1+.25, s+.62))).join(P.box(.03, .07, .07, "lightgreen", .005, (x0-.15, y1+.25, s+1.18)))


# ------------------------------------------------------------------ things only a carrier has
def hooks(rows=5, cols=7, dx=.32, dz=.30):
    """Thirty-five hooks on a board, a clean mug on every one. Front faces -Y, bottom row at z = 0."""
    m = P.box(cols*dx+.12, .03, rows*dz+.16, "wood", .008, (0, .015, rows*dz/2-.05))
    cols_ = ("#C9C4B4", "#5F7F86", "#B8923A", "#8B3A2C", "#E4DDD2", "#4F6B53", "#3C4550")
    for j in range(rows):
        for i in range(cols):
            x, z = (i-(cols-1)/2)*dx, j*dz
            m.join(P.tube([(x, 0, z+.12), (x, -.07, z+.10), (x, -.075, z+.14)], .006, "bare", 5))
            m.join(O.mug(cols_[(i*3+j*2) % 7]).turned("z", -90).turned("x", 8).at(x-.0, -.075+.062-.07, z-.0))
            m.join(P.box(.13, .004, .035, O.TAG, 0, (x, -.002, z+.17)))
    return m


def shelf(w=2.4, h=2.1, d=.5, levels=4, seed=1, what="boxes"):
    """Steel shelving. Front faces -Y."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.05, .05, h, O.DGREY, 0, (a*(w/2-.025), b*(d/2-.025), h/2)))
    for k in range(levels):
        z = .12+k*(h-.2)/levels
        m.join(P.box(w, d, .03, O.RIB, 0, (0, 0, z)))
        x, top = -w/2+.08, (h-.2)/levels-.1
        while x < w/2-.2:
            if what == "sheets":                                 # box files standing in rows
                ww, hh = .07, .30
                c = ("#C9C1AC", "#7D8680", "#A9834A", "#6E7F88")[int(rng.integers(4))]
                m.join(P.box(ww, .26, hh, pal(c, .85), .004, (x+ww/2, -.06, z+.015+hh/2)))
                m.join(P.box(.045, .004, .08, O.TAG, 0, (x+ww/2, -.193, z+.2)))
                x += ww+(.008 if rng.random() > .12 else .16)
            else:
                ww, hh = float(rng.uniform(.28, .55)), float(rng.uniform(.55, .95))*top
                m.join(P.box(ww, d*.8, hh, ("sage", O.RIB, pal("#7D7053", .8), O.DGREY)[int(rng.integers(4))], .015, (x+ww/2, 0, z+.015+hh/2)))
                m.join(P.box(.12, .004, .07, O.TAG, 0, (x+ww/2, -d*.4-.003, z+hh*.6)))
                x += ww+.05
    return m


def tank(r=.8, ln=2.8):
    """Fuel tank on a cradle, along Y. The delivery the Patience never had."""
    m = P.lathe([(0, 0), (r*.7, .06), (r, .35), (r, ln-.35), (r*.7, ln-.06), (0, ln)], pal("#C9C6BC", .45, .2), 24).turned("x", -90).at(0, -ln/2, r+.25)
    for y in (-ln*.28, ln*.28):
        m.join(P.box(r*2.1, .18, .5, O.YELLOW, .02, (0, y, .25)))
        m.join(P.cyl(r*1.02, .08, O.DGREY, 24).turned("x", -90).at(0, y-.04, r+.25))
    return m.join(P.cyl(.16, .14, O.RED, 12).turned("x", 90).at(0, -ln/2+.02, r+.25))


def valve(r=.22):
    """Valve wheel facing -Y."""
    m = P.tube([(r*math.cos(t), -.12, r*math.sin(t)) for t in np.linspace(0, 2*math.pi, 17)], .018, O.RED, 6)
    for a in (0, 60, 120):
        c, s = r*math.cos(math.radians(a)), r*math.sin(math.radians(a))
        m.join(P.rod((-c, -.12, -s), (c, -.12, s), .012, O.RED, 6))
    return m.join(P.rod((0, 0, 0), (0, -.14, 0), .03, STEEL, 8))


def torpedo(ln=4.2, r=.3):
    """Along Y, on z = 0."""
    m = P.lathe([(r*.5, 0), (r, .15), (r, ln-.8), (r*.55, ln-.15), (0, ln)], pal("#8B8E90", .45, .4), 16, True).turned("x", -90).at(0, -ln/2, r)
    m.join(P.cyl(r*1.02, .2, O.YELLOW, 16).turned("x", -90).at(0, ln*.12, r))
    for a in (45, 135, 225, 315):
        m.join(P.box(.03, .5, .28, O.DGREY, 0, (0, -ln/2+.35, r*1.1)).turned("y", a).at(0, 0, r))
    return m


def lockers(w=1.2, h=1.8, d=.45, cols=2, rows=3, mat="sage"):
    """The Ostrell locker wall with plain bar handles, light enough for a ship with thirty of them."""
    m = P.box(w, d, h, O.DGREY, 0, (0, 0, h/2))
    for i in range(cols):
        for j in range(rows):
            cw, ch = w/cols, h/rows
            x, z = -w/2+cw*(i+.5), ch*(j+.5)
            m.join(P.box(cw-.03, .03, ch-.03, mat, .012, (x, -d/2-.012, z)))
            m.join(P.box(.17, .03, .025, O.BLACK, 0, (x, -d/2-.045, z)))
            m.join(P.box(.12, .004, .07, O.YELLOW if (i+j) % 3 == 1 else O.TAG, 0, (x, -d/2-.029, z-ch*.28)))
            for e in (-1, 1):
                m.join(P.box(.035, .03, .06, O.BLACK, 0, (x+e*cw*.3, -d/2-.035, z+ch/2-.04)))
    return m


def cart():
    """Yellow tool cart."""
    m = P.box(1.1, .6, .5, O.YELLOW, .03, (0, 0, .6)).join(P.box(1.0, .5, .05, O.DGREY, .01, (0, 0, .88)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.cyl(.16, .08, O.BLACK, 14).turned("x", 90).at(a*.45, b*.22+.04, .16)).join(P.cyl(.07, .09, O.GREY, 8).turned("x", 90).at(a*.45, b*.22+.045, .16))
    return m.join(P.tube([(.55, -.2, .8), (.75, -.2, 1.05), (.75, .2, 1.05), (.55, .2, .8)], .016, O.BLACK, 6, .05))
