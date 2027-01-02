"""Straight-walled decks for a ship far bigger than its rooms: rooms, doors, stairs and what stands in them.

Rooms are boxes that share walls. List every door first, then the rooms: a room cuts its own walls for
any door on its edge. Coordinates are build axes in metres.
"""
import itertools
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, fittings as F, prims as P, rot
from shipkit.mats import STEEL, pal
from shipkit.ship import game
from stoat import ostrell as O
from . import kit as K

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


TURN = {"y+": 0, "y-": 180, "x+": -90, "x-": 90}


def bar(a, b, w, mat, h=None):
    """Square bar from a to b with sharp edges, a quarter of the cost of O.beam."""
    ln = float(np.linalg.norm(np.subtract(b, a)))
    return P.box(w, h or w, ln, mat, 0, (0, 0, ln/2)).moved(P.between(a, b))


def flat(pt, a, z0, z1, w, d):
    """The two flanges, foot plate and stiffeners of a big wall frame."""
    m = Mesh()
    def slab(u0, u1, v0, v1, q0, q1, mat=O.RIB):
        c = [np.array(pt(u, v, q)) for u in (u0, u1) for v in (v0, v1) for q in (q0, q1)]
        lo, hi = np.min(c, 0), np.max(c, 0)
        m.join(P.box(*(hi-lo), mat, 0, (lo+hi)/2))
    slab(a-w/2, a+w/2, z0, z1, d-.04, d)
    slab(a-w/2, a+w/2, z0, z1, 0, .03)
    slab(a-w/2-.08, a+w/2+.08, z0, z0+.03, 0, d+.08, "darkmetal")
    for z in np.arange(z0+2.4, z1-.5, 3.2) if fine() else ():
        slab(a-w/2+.02, a+w/2-.02, z, z+.03, .03, d-.04)
    return m


class Decks:
    def __init__(self, ship):
        self.ship, self.ins, self.doors, self.bays, self.kept, self.fires, self.clear = ship, ship.inside, [], [], [], set(), {}
        ship.frames, ship.hung = self.frames, self.hung = [], []    # where wall frames stand and where things hang, for the tests
        self.behind = ship.part("walls_behind", where="inside") if ship.name == "patience_wreck" else None   # a wall is one face, and sunlight through the torn hull does not see it from behind

    def door(self, name, x, y, z, normal, w, h, joins, airtight=False, leaf=True, slide=1, thick=0.0):
        """thick: how much further off the walls stand on both sides."""
        self.doors.append(dict(thick=thick, name=name, x=x, y=y, z=z, n=normal, w=w, h=h, joins=joins, airtight=airtight, leaf=leaf, slide=slide))

    def keep(self, x, y, z, r=.6):
        """Leave the wall alone round here."""
        self.kept.append((x, y, z, r))

    def hang_doors(self):
        ship = self.ship
        for d in self.doors:
            turn = rot("z", 90 if d["n"] == "x" else 0)
            at = (d["x"], d["y"], d["z"])
            ax = "y" if d["n"] == "x" else "x"
            size = lambda w, t, h: (t, w, h) if d["n"] == "x" else (w, t, h)
            col = O.ORANGE if d["airtight"] else O.RIB
            place = chain(T(*at), turn)
            self.ins.join(P.door_frame(d["w"], d["h"], .34, col).moved(place))
            self.ins.join(P.box(d["w"], .5, .014, O.YELLOW, 0, (0, 0, .007)).moved(place))
            for e in (-1, 1):                                    # rubber seal, bolts and a lamp over the door on both sides
                if fine():
                    for z in (.3, d["h"]*.5, d["h"]-.3):
                        for x in (-1, 1):
                            self.ins.join(K.screws([(x*(d["w"]/2+.045), 0, z)], .012).at(0, -.17, 0).moved(rot("z", 0 if e < 0 else 180)).moved(place))
                    self.ins.join(P.box(.22, .05, .05, O.BLACK, 0, (0, e*.195, d["h"]+.045)).moved(place)).join(P.box(.16, .012, .025, "lightgreen", 0, (0, e*.225, d["h"]+.045)).moved(place))
            ship.solid((d["x"], d["y"], d["z"]-.1), size(d["w"], .3, .2), kind="floor")
            if d["leaf"]:
                leaf = ship.part(d["name"], at, where="inside")
                leaf.join(door_leaf(d["w"]-.01, d["h"]-.01, d["airtight"]).moved(turn))
                ship.moves(leaf, d["name"], slide=d["slide"]*(d["w"]+.02), axis=ax)
                ship.solid((d["x"], d["y"], d["z"]+d["h"]/2), size(d["w"], .07, d["h"]), door=d["name"])
                ship.door(d["name"], at, (d["w"], d["h"]), d["joins"], d["airtight"])

    def on_wall(self, side, line, a, z, mesh, d=0.0):
        """Hang something on the inside of a wall, its middle a metres along and z up."""
        s = 1 if side[1] == "+" else -1
        f = line-s*(WALL+d)
        x, h = [v[0] for v in mesh.v], [v[2] for v in mesh.v]
        self.hung.append(((f, a, z) if side[0] == "x" else (a, f, z), side[0], min(x, default=0), max(x, default=0), min(h, default=0), max(h, default=0), min((v[1] for v in mesh.v), default=0)))
        self.ins.join(mesh.moved(chain(T(*((f, a, z) if side[0] == "x" else (a, f, z))), rot("z", TURN[side]))))

    def room(self, name, label, x0, x1, y0, y1, z0, z1, deck, wall="panelgrey", floor="deckdark", ceil="armourdark",
             windows=(), openings=(), floor_holes=(), ceil_holes=(), lamps=(1, 2), energy=1.0, lean=(), walk=(),
             posts=2.0, frame=None, pipes=True, lamp=True, reach=7.0, floors=True, record=True, dado="sage", dado_h=1.12, bare=(), dress=True, beams=2.6):
        """windows, openings: (side, a0, a1, z0, z1); side is x-, x+, y- or y+. holes: (x0, y0, x1, y1).
        bare: (side, a0, a1) stretches of wall kept free of posts. lean: sides whose upper half slopes in, the Ostrell way. walk: (x0, x1, y0, y1) slatted strips."""
        ins, ship, bare = self.ins, self.ship, [*bare, *self.clear.get(name, ())]
        if record:
            ship.room(name, label, (x0, y0, z0), (x1, y1, z1), deck)
        k, dep = z0+1.5, min(.6, (z1-z0-1.5)*.42)                # where a sloped wall starts to lean, and how far
        for side in ("x-", "x+", "y-", "y+"):
            axis, s = side[0], (1 if side[1] == "+" else -1)
            line = {"x-": x0, "x+": x1, "y-": y0, "y+": y1}[side]
            a0, a1 = (y0, y1) if axis == "x" else (x0, x1)
            doors = [(d[o]-d["w"]/2, d["z"], d[o]+d["w"]/2, d["z"]+d["h"]) for d in self.doors for o in ("y" if axis == "x" else "x",)
                     if d["n"] == axis and abs(d[axis]-line) < .15 and a0 < d[o] < a1 and z0-.01 <= d["z"] < z1]
            wins = [(w[1], w[3], w[2], w[4]) for w in windows if w[0] == side]
            opens = [(w[1], w[3], w[2], w[4]) for w in openings if w[0] == side]
            face = line-s*WALL
            o = "y" if axis == "x" else "x"                      # stop short at a corner that a door slides past
            short = [WALL*any(d["n"] == o and abs(d[o]-e) < .15 and abs(d[axis]-line) < d["w"]*1.6+.1 and z0-.1 < d["z"] < z1 for d in self.doors) for e in (a0, a1)]
            seen = lambda a: max(a0+short[0], min(a1-short[1], a))
            pt = lambda a, z, d=0.0: (face-s*d, seen(a), z) if axis == "x" else (seen(a), face-s*d, z)
            ccw = (s > 0) == (axis == "x")                       # winding that faces the room
            quad = lambda q, m: ins.add(q[::-1] if ccw else q, [(0, 1, 2, 3)], m)
            for u0, u1, v0, v1 in grid((a0, a1), (z0, z1), doors+wins+opens):
                quad([pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)], wall)
                if self.behind:
                    b, t = v0-.05*(v0 == round(z0, 4)), v1+.05*(v1 == round(z1, 4))    # past the floor and the back of the ceiling, or a line of sun comes in between
                    l, h = u0-.09*(u0 == round(a0, 4)), u1+.09*(u1 == round(a1, 4))
                    at = lambda a, z: (line+s*.08, a, z) if axis == "x" else (a, line+s*.08, z)    # as deep in the wall as it goes: the game's shadows miss what is right behind a face
                    q = [at(l, b), at(l, t), at(h, t), at(h, b)]
                    self.behind.add(q[::-1] if ccw else q, [(0, 1, 2, 3)], "darkmetal")
            for u0, u1, v0, v1 in grid((a0, a1), (z0, z1), doors+opens):
                c = pt((u0+u1)/2, (v0+v1)/2, -WALL/2)
                ship.solid(c, (WALL, u1-u0, v1-v0) if axis == "x" else (u1-u0, WALL, v1-v0))
            for u0, v0, u1, v1 in wins:
                quad([pt(u0, v0, -WALL), pt(u1, v0, -WALL), pt(u1, v1, -WALL), pt(u0, v1, -WALL)], "glassclear")
                n = max(1, round((u1-u0)/1.5))
                rim = lambda a, b: ins.join(bar(a, b, .09, O.DGREY, .24))
                rim(pt(u0, v0, -WALL), pt(u1, v0, -WALL))
                rim(pt(u0, v1, -WALL), pt(u1, v1, -WALL))
                for i in range(n+1):
                    a = u0+(u1-u0)*i/n
                    rim(pt(a, v0, -WALL), pt(a, v1, -WALL))
            busy = [(b[0]-.2, b[2]+.2) for b in doors+opens]
            edges = sorted([a0]+[v for b in busy for v in b]+[a1])
            runs = [(max(a0, p), min(a1, q)) for p, q in zip(edges, edges[1:]) if q-p > .5 and not any(b[0] < (p+q)/2 < b[1] for b in busy)]
            slope = side in lean
            for p0, p1 in runs:
                if slope:
                    quad([pt(p0, k, .01), pt(p1, k, .01), pt(p1, z1, dep), pt(p0, z1, dep)], wall)
                    for a in (p0, p1):                           # close the ends of the slope
                        ins.add([pt(a, k, .01), pt(a, z1, dep), pt(a, z1, 0)], [(0, 1, 2), (2, 1, 0)], O.RIB)
                n = max(1, round((p1-p0)/posts)) if posts else 0
                at = [p0+(p1-p0)*(i+.5)/n for i in range(n)]
                for a in at if fine() or slope else ():
                    if any(w[0]-.05 < a < w[2]+.05 for w in wins) or any(b[0] == side and b[1] < a < b[2] for b in bare):
                        continue
                    self.post(pt, a, z0, k if slope else None, z1, dep, *(frame or ((.12, .11) if slope else (.10, .07))))
                for u, v in zip([p0]+at, at+[p1]):               # the stretches between posts, for things on walls
                    lo, hi = (o+"-", o+"+")                      # clear of a next wall that leans in over the corner
                    u, v = max(u, a0+dep+.1) if lo in lean else u, min(v, a1-dep-.1) if hi in lean else v
                    if dress and v-u > .7 and not any(w[0]-.3 < (u+v)/2 < w[2]+.3 for w in wins) and not any(b[0] == side and b[1] < (u+v)/2 < b[2] for b in bare):
                        self.bays.append((name, side, line, (u+v)/2, v-u, z0, z1, slope))
                cuts = sorted([p0, p1]+[a for w in wins for a in (w[0], w[2]) if p0 < a < p1])
                for a, b in zip(cuts, cuts[1:]) if dado else ():  # it dips under a window
                    h = min([dado_h]+[w[1]-z0-.11 for w in wins if w[0] < (a+b)/2 < w[2]])
                    quad([pt(a, z0+.1, .012), pt(b, z0+.1, .012), pt(b, z0+h, .012), pt(a, z0+h, .012)], dado)
                    ins.join(bar(pt(a, z0+h+.03, .01), pt(b, z0+h+.03, .01), .05, O.ORANGE, .03))
                ins.join(bar(pt(p0, z0+.06, .02), pt(p1, z0+.06, .02), .12, O.BLACK, .06))
        if floors:
            for u0, u1, v0, v1 in grid((x0, x1), (y0, y1), floor_holes):
                ins.add([(u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0)], [(0, 1, 2, 3)], floor)
                ship.solid(((u0+u1)/2, (v0+v1)/2, z0-.1), (u1-u0+.04, v1-v0+.04, .2), kind="floor")
        for u0, u1, v0, v1 in grid((x0, x1), (y0, y1), ceil_holes):
            ins.add([(u0, v1, z1), (u1, v1, z1), (u1, v0, z1), (u0, v0, z1)], [(0, 1, 2, 3)], ceil)
            if self.behind:
                l, h, n, f = u0-.09*(u0 == round(x0, 4)), u1+.09*(u1 == round(x1, 4)), v0-.09*(v0 == round(y0, 4)), v1+.09*(v1 == round(y1, 4))
                self.behind.add([(l, n, z1+.03), (h, n, z1+.03), (h, f, z1+.03), (l, f, z1+.03)], [(0, 1, 2, 3)], "darkmetal")
        for u0, u1, v0, v1 in walk:                              # slatted strip in a frame
            ins.join(P.box(u1-u0, v1-v0, .02, "grate", 0, ((u0+u1)/2, (v0+v1)/2, z0+.01)))
            for sx, sy, cx, cy in ((.04, v1-v0, u0, (v0+v1)/2), (.04, v1-v0, u1, (v0+v1)/2), (u1-u0+.04, .04, (u0+u1)/2, v0), (u1-u0+.04, .04, (u0+u1)/2, v1)):
                ins.join(P.box(sx, sy, .026, STEEL, 0, (cx, cy, z0+.013)))
        nx, ny = lamps
        cols = [x0+(x1-x0)*(i+.5)/max(1, nx) for i in range(nx)]
        lines = [y0+(y1-y0)*(j+.5)/max(1, ny) for j in range(ny)]
        inside = lambda x, y, e=0.0: any(h[0]-e < x < h[2]+e and h[1]-e < y < h[3]+e for h in ceil_holes)
        for i, x in enumerate(cols):
            for j, y in enumerate(lines):
                if lamp and not inside(x, y):
                    K.square_lamp(ship, f"light_{name}_{i+1}_{j+1}", x, y, z1, energy*3.6, reach)
        if pipes and fine() and y1-y0 > 2:
            n = max(1, round((y1-y0)/beams))                     # deck beams overhead, clear of the lamps
            for i in range(n):
                y = y0+(y1-y0)*(i+.5)/n
                near = min(lines, key=lambda l: abs(l-y)) if lines else 1e9
                if abs(near-y) < .45:
                    y = near+(.45 if y >= near else -.45)
                for u0, u1, _, _ in grid((x0+.1, x1-.1), (y-.01, y+.01), ceil_holes):
                    ins.join(P.box(u1-u0, .05, .14, O.DGREY, 0, ((u0+u1)/2, y, z1-.07))).join(P.box(u1-u0, .16, .02, O.DGREY, 0, ((u0+u1)/2, y, z1-.15)))
            x = (cols[0]+cols[1])/2-.24 if nx > 1 else x0+(x1-x0)*.2
            for j, m in enumerate(PIPE):
                r = (.05, .03, .06, .022)[j]
                if not any(h[0]-.1 < x+j*.16 < h[2]+.1 for h in ceil_holes):
                    ins.join(K.rod((x+j*.16, y0+.1, z1-.09), (x+j*.16, y1-.1, z1-.09), r, m, 8))
                    for side, yy, f in (("y-", y0+.1, 1), ("y+", y1-.1, -1)):
                        if side not in lean:                     # a ring where it goes through the wall
                            ins.join(P.box(r*2+.06, .02, r*2+.06, STEEL, 0, (x+j*.16, yy+f*.01, z1-.09)))

    def post(self, pt, a, z0, knee, z1, dep, w, d):
        """Wall frame. knee: where a sloped wall starts to lean, or None for a straight one."""
        self.frames.append((pt(a, z0), pt(a, z1), w))
        if knee is None:
            if w > .2:                                           # a big one is an I-beam on a foot plate
                self.ins.join(bar(pt(a, z0, d*.5), pt(a, z1, d*.5), w*.25 if abs(pt(1, 0)[0]-pt(0, 0)[0]) > .5 else d, O.RIB, d if abs(pt(1, 0)[0]-pt(0, 0)[0]) > .5 else w*.25))
                self.ins.join(flat(pt, a, z0, z1, w, d))
                return
            self.ins.join(bar(pt(a, z0, .03), pt(a, z1, .03), w, O.RIB, d))
            return
        t = math.atan2(dep, z1-knee)/2
        prof = [(0, z0), (0, knee), (dep, z1), (dep+d/math.cos(2*t), z1), (d, knee-d*math.tan(t)), (d, z0)]
        v = [pt(a+e, z, q) for e in (-w/2, w/2) for q, z in prof]
        m = Mesh().add(v, [(4, 5, 11, 10), (3, 4, 10, 9), (0, 1, 4, 5), (1, 2, 3, 4), (6, 11, 10, 7), (7, 10, 9, 8)], O.RIB)
        c = np.mean(v, 0)
        m.f = [(i if np.dot(np.cross(np.subtract(v[i[1]], v[i[0]]), np.subtract(v[i[2]], v[i[0]])), np.mean([v[k] for k in i], 0)-c) > 0 else i[::-1], g, s, u) for i, g, s, u in m.f]
        self.ins.join(m)

    def dress(self):
        """Put a fitting on every stretch of wall that has nothing in front of it. Call it last."""
        if not fine():
            return
        ship, n = self.ship, 0
        game_solids = [(np.array(s["pos"]), np.array(s["quat"]), np.array(s["half"])) for s in ship.data["solids"] if s["kind"] == "furniture"]
        points = [t["pos"] for t in ship.data["terms"]]+[l["foot"] for l in ship.data["ladders"]]
        def free(p, r):
            g = np.array(game(p))
            for c, q, h in game_solids:
                v = g-c
                t = 2*np.cross(-q[:3], v)
                if np.all(np.abs(v+q[3]*t+np.cross(-q[:3], t)) < h+(r, .25, r)):
                    return False
            return all(np.linalg.norm(g-np.array(t)) > r+.35 for t in points) and all(math.dist(p, k[:3]) > k[3]+r for k in self.kept)
        put, last, count = {}, {}, itertools.count(1)
        label = lambda: next(count)                              # no two hatches say the same
        for name, side, line, a, w, z0, z1, slope in self.bays:
            s = 1 if side[1] == "+" else -1
            c = lambda z, d=.25: (line-s*d, a, z) if side[0] == "x" else (a, line-s*d, z)
            tall, i = z1-z0, put.get(name, 0)
            if abs(a-last.get((name, side), -99)) < (4.4 if tall < 5 else 6.0):
                continue                                         # one to every couple of metres is enough
            up = free(c(z0+1.75, .3 if not slope else .45), .3)
            low = free(c(z0+.6), .3)
            if not up and not low:
                continue
            put[name], last[name, side] = i+1, a
            if up:
                self.kept.append((*c(z0+1.75, .3 if not slope else .45), .45))    # or the next wall's fitting cuts into it in the corner
            pick = i % 5
            if up and not slope:
                z = z0+min(2.05, tall-.55)
                if pick == 0:
                    self.on_wall(side, line, a, z, K.vent(min(.62, w-.3), .40))
                elif pick == 1:
                    self.on_wall(side, line, a, z0+1.62, K.jbox(min(tall-1.62, 2.4), 1.25 if low else 0, ("lightgreen", "lightamber")[:1+i % 2], tall > 4.5))
                elif pick == 2 or name in self.fires and pick == 3:
                    self.on_wall(side, line, a, z-.15, K.hatch(min(.9, w-.3), .62, O.GREY, True, 4 if i % 2 else 0, label()))
                elif pick == 3 and low:
                    self.fires.add(name)
                    self.on_wall(side, line, a, z0+1.05, K.fire_point())
                elif pick == 4:
                    self.on_wall(side, line, a, z0+1.55, K.intercom())
            elif up:                                             # on the sloped upper half
                t = math.degrees(math.atan2(min(.6, (tall-1.5)*.42), tall-1.5))
                m = K.vent(min(.62, w-.3), .36) if i % 2 else K.hatch(min(.9, w-.3), .55, O.GREY, True, 4, label())
                self.on_wall(side, line, a, z0+1.5+(tall-1.5)*.5, m.moved(rot("x", t)), min(.6, (tall-1.5)*.42)*.5+.01)
            elif low:
                self.on_wall(side, line, a, z0+.62, K.hatch(min(.8, w-.35), .5, "sage", label=label()) if i % 2 else K.vent(.5, .24), .012)
        for d in self.doors:                                     # switches by every door, on both sides
            e = -d["slide"] if d["leaf"] else 1
            for s in (-1, 1):
                o = e*(d["w"]/2+.28)
                side = d["n"]+("+" if s < 0 else "-")
                a, l = (d["y"], d["x"]) if d["n"] == "x" else (d["x"], d["y"])
                p = (l+s*.2, a+o, d["z"]+1.3) if d["n"] == "x" else (a+o, l+s*.2, d["z"]+1.3)
                if free(p, .05):
                    self.on_wall(side, l, a+o, d["z"]+1.38, K.switches(), d["thick"])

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
            self.ins.join(bar(np.add(a, (0, 0, .06)), np.add(b, (0, 0, .02)), .05, O.DGREY, .26))
            self.ins.join(K.tube([np.add(a, (0, 0, .30)), np.add(a, (0, 0, .98)), np.add(b, (0, 0, .98)), np.add(b, (0, 0, .30))], .02, O.ORANGE, 8, .10))
            self.ins.join(K.rod(np.add(a, (0, 0, .55)), np.add(b, (0, 0, .55)), .014, O.ORANGE, 6))
            for t in (0, .35, .67, 1):
                p = np.add(a, np.subtract(b, a)*t)
                self.ins.join(K.rod(p+(0, 0, .05), p+(0, 0, .98 if 0 < t < 1 else .5), .018, O.ORANGE, 6)).join(P.box(.05, .10, .10, STEEL, 0, p+(e*.01, 0, .12)))

    def rail(self, *pts, z):
        """Guard rail through (x, y) points on a floor, with a kick board and a box you cannot walk through."""
        for a, b in zip(pts, pts[1:]):
            a, b = np.array([*a, z]), np.array([*b, z])
            self.ins.join(K.tube([a+(0, 0, .006), a+(0, 0, 1.0), b+(0, 0, 1.0), b+(0, 0, .006)], .02, O.ORANGE, 8, .08)).join(K.rod(a+(0, 0, .52), b+(0, 0, .52), .015, O.ORANGE, 6))
            self.ins.join(bar(a+(0, 0, .07), b+(0, 0, .07), .012, O.YELLOW, .12) if abs(a[0]-b[0]) > abs(a[1]-b[1]) else bar(a+(0, 0, .07), b+(0, 0, .07), .12, O.YELLOW, .012))
            n = max(1, round(np.linalg.norm(b-a)/1.2))
            for i in range(n+1):
                p = a+(b-a)*i/n
                if 0 < i < n:
                    self.ins.join(K.rod(p+(0, 0, .006), p+(0, 0, .99), .017, O.ORANGE, 6))
                self.ins.join(P.box(.11, .11, .012, STEEL, 0, p+(0, 0, .006)))
            s = np.abs(b-a)+(.05, .05, 0)
            self.ship.solid((a+b)/2+(0, 0, .5), (s[0], s[1], 1.0), kind="furniture")

    def lift(self, name, x0, x1, y0, y1, stops):
        """A plate that climbs two racks on the starboard wall of its shaft. stops: floor heights, lowest first."""
        x, y, z = (x0+x1)/2, (y0+y1)/2, stops[0]
        w, d = x1-x0, y1-y0
        p = self.ship.part(name, (x, y, z), where="inside")
        p.join(P.box(w-.1, d-.1, .05, "grate", 0, (0, 0, .055))).join(P.box(w-.14, d-.14, .03, "darkmetal", 0, (0, 0, .015)))
        for e in (-1, 1):
            p.join(P.box(w-.1, .06, .07, O.YELLOW, .01, (0, e*(d-.12)/2, .046))).join(P.box(.06, d-.24, .07, O.YELLOW, .01, (e*(w-.12)/2, 0, .046)))
            p.join(P.box(.10, .16, 1.0, O.YELLOW, .01, (w/2-.06, e*(d/2-.18), .52))).join(K.cyl(.05, .05, STEEL, 12).turned("y", 90).at(w/2-.04, e*(d/2-.18), .25)).join(K.cyl(.05, .05, STEEL, 12).turned("y", 90).at(w/2-.04, e*(d/2-.18), .85))
        yy = d/2-.1
        p.join(K.tube([(-w/2+.12, yy, .08), (-w/2+.12, yy, 1.05), (w/2-.14, yy, 1.05), (w/2-.14, yy, .08)], .02, O.YELLOW, 8, .08)).join(K.rod((-w/2+.12, yy, .55), (w/2-.14, yy, .55), .015, O.YELLOW, 6))
        p.join(P.box(.20, .05, .26, O.DGREY, .01, (.55, yy, .93)))
        for i, c in enumerate(("lightgreen", O.TAG, O.TAG, O.RED)):
            p.join(P.box(.03, .012, .03, c, 0, (.49+.06*(i % 2)+.03, yy-.03, .98-.09*(i//2))))
        self.ship.moves(p, name, slide=stops[-1]-z, axis="z")
        self.ship.solid((x, y, z+.04), (x1-x0-.1, y1-y0-.1, .08), kind="floor")
        self.ship.data["lifts"].append({"name": name, "part": name, "group": name, "stops": [game((x, y, s)) for s in stops],
                                        "size": [round(x1-x0, 2), round(y1-y0, 2)]})
        top = stops[-1]+1.3
        for e in (-1, 1):                                        # racks, tied back to the wall at every deck and between
            q = y+e*(d/2-.18)
            self.ins.join(P.box(.10, .14, top-z, "darkmetal", .01, (x1+.09, q, (top+z)/2))).join(P.box(.02, .05, top-z, STEEL, 0, (x1+.03, q, (top+z)/2)))
            for h in np.arange(z+1.4, stops[-2]+3, 2.2):
                self.ins.join(P.box(4.9-x1-.13, .08, .10, O.DGREY, 0, ((4.9+x1+.13)/2, q, h)))
        self.ins.join(P.box(.30, d-.3, .20, O.DGREY, .02, (x1+.09, y, top+.05)))
        for i, s in enumerate(stops):
            self.ship.term(f"term_{name}_{i+1}", (x0-.24, y1+.25, s+1.2), "lift", (-1, 0, 0))
            c = Mesh().join(P.box(.16, .16, .012, STEEL)).join(P.box(.09, .09, 1.05, O.DGREY, .01, (0, 0, .53))).join(P.box(.14, .18, .26, O.YELLOW, .015, (0, 0, 1.18)))
            for zz, col in ((1.24, "lightgreen"), (1.13, O.TAG)):
                c.join(K.cyl(.026, .02, STEEL, 12).turned("y", -90).at(-.068, 0, zz)).join(K.cyl(.019, .03, col, 12).turned("y", -90).at(-.068, 0, zz))
            self.ins.join(c.at(x0-.08, y1+.25, s))


def door_leaf(w, h, heavy=False):
    """Sliding door: pressed panels, a porthole in a bolted ring, a sunk pull on each side, and bracing if it holds air."""
    m = P.box(w, .07, h, "sage", .012, (0, 0, h/2))
    for s in (-1, 1):
        g = Mesh()
        for z, hh in ((h*.24, h*.36), (h*.755, h*.40)):
            g.join(K.border(w*.80, hh, .03, O.RIB).at(0, -.044, z))
        g.join(K.quad(0, -.041, h*.495, w*.98, .07, O.YELLOW))
        z = h*.76
        g.join(K.lathe([(.187, 0), (.176, .022), (.135, .022), (.128, .006)], STEEL, 24).turned("x", 90).at(0, -.034, z)).join(K.lathe([(.130, .006), (0, .006)], "glass", 24).turned("x", 90).at(0, -.034, z))
        for a in np.linspace(0, 2*math.pi, 8, endpoint=False) if fine() else ():
            g.join(K.quad(.156*math.cos(a), -.060, z+.156*math.sin(a), .018, .018, O.BLACK))
        g.join(K.quad(w*.44-.02, -.041, h*.58, .07, .24, O.BLACK)).join(P.box(.022, .03, .18, STEEL, .005, (w*.44-.02, -.052, h*.58)))
        if heavy:
            for zz in (h*.24-h*.09, h*.24+h*.09):
                g.join(P.box(w*.78, .03, .07, O.DGREY, .008, (0, -.05, zz)))
        m.join(g if s < 0 else g.turned("z", 180))
    return m


# ------------------------------------------------------------------ things only a carrier has
def hooks(rows=5, cols=7, dx=.32, dz=.30):
    """Thirty-five hooks on a board, a clean mug on every one. Front faces -Y, bottom row at z = 0."""
    m = P.box(cols*dx+.12, .03, rows*dz+.16, "wood", .008, (0, .015, rows*dz/2-.05))
    cols_ = ("#C9C4B4", "#5F7F86", "#B8923A", "#8B3A2C", "#E4DDD2", "#4F6B53", "#3C4550")
    for j in range(rows):
        for i in range(cols):
            x, z = (i-(cols-1)/2)*dx, j*dz
            m.join(P.tube([(x, 0, z+.12), (x, -.07, z+.10), (x, -.075, z+.14)], .006, "bare", 4))
            m.join(K.mug(cols_[(i*3+j*2) % 7], 7).turned("z", 90).turned("x", 8).at(x, -.075-.052, z+.035))
            m.join(K.quad(x, -.004, z+.12, .05, .05, "bare"))
    return m
