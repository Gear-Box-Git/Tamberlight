"""The Commons from inside: hold, gallery, the Street and its sheds, engine room, stair tower, bridge."""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from .plan import *
from .parts import reveal, wall_x, wall_y

SKIN = pal("#CFC6B2", .9)


class Fit:
    """Stands furniture against walls. c is the place along the wall, d how deep the thing is."""

    def __init__(self, ship, name, x, y, z):
        self.ship, self.name, self.x, self.y, self.z = ship, name, x, y, z

    def at(self, mesh, x, y, turn=0, solid=None, up=0.0):
        self.ship.inside.join(mesh, chain(T(x, y, self.z[0]+up), rot("z", turn)))
        if solid:
            self.ship.solid((x, y, self.z[0]+solid[2]/2), solid, rot("z", turn), "furniture")

    def wall(self, mesh, wall, c, w=0, d=0, h=0, up=0.0, off=0.02):
        """Things with their back at y = 0 facing -Y, put against a wall."""
        x, y, t = {"+x": (self.x[1]-off, c, -90), "-x": (self.x[0]+off, c, 90), "+y": (c, self.y[1]-off, 0), "-y": (c, self.y[0]+off, 180)}[wall]
        self.ship.inside.join(mesh, chain(T(x, y, self.z[0]+up), rot("z", t)))
        if w:
            nx, ny = {"+x": (-1, 0), "-x": (1, 0), "+y": (0, -1), "-y": (0, 1)}[wall]
            size = (d, w, h) if wall[1] == "x" else (w, d, h)
            self.ship.solid((x+nx*d/2, y+ny*d/2, self.z[0]+up+h/2), size, kind="furniture")

    def term(self, use, wall, c, d=.5, up=1.1, name=None):
        x, y, f = {"+x": (self.x[1]-d, c, (-1, 0, 0)), "-x": (self.x[0]+d, c, (1, 0, 0)), "+y": (c, self.y[1]-d, (0, -1, 0)), "-y": (c, self.y[0]+d, (0, 1, 0))}[wall]
        self.ship.term("term_"+(name or f"{self.name}_{use}"), (x, y, self.z[0]+up), use, f)


def inside(ship, sh):
    if not fine():
        return
    d = W.Deck(ship)
    a, b, c = STREET
    G = (6.4, -14.0, 19.84, -7.6)
    d.room("hold", "Hold", (-8.0, 8.0), (20.0, BOW-.16), (HOLD_Z, HOLD_TOP), 0, "ribbed", "deck", "plate")
    d.room("gallery", "Tank gallery", (-G[0], G[0]), (G[1], G[2]), (HOLD_Z, G[3]), 0, "plate", "grate", "ribbed")
    d.room("street", "The Street", (-4.0, 4.0), (a, b), (0, c), 1, "lining", "deck", "canvas")
    e = ENGINE
    d.room("engine", "Engine room", (-e[0], e[0]), (e[1], e[2]), (0, e[3]), 1, "plate", "grate", "ribbed")
    d.room("stairs", "Stair tower", (-4.0, 4.0), (TOWER[0], TOWER[1]), (0, TOWER[2]), 1, "lining", "deck", "ribbed")
    hw, y0, y1, top = BRIDGE
    d.room("bridge", "Bridge", (-hw, hw), (y0, y1), (BRIDGE_Z, top), 2, pal(W.GREEN, .7), "deck", "canvas")
    fits = {}
    for r in SHEDS:
        x = (4.16, r.depth) if r.side > 0 else (-r.depth, -4.16)
        d.room(r.name, r.label, x, (r.y0, r.y1), (0, r.h), 1, r.wall, r.floor, r.ceil)
        fits[r.name] = Fit(ship, r.name, x, (r.y0, r.y1), (0, r.h))
    # openings
    d.cut("hold", "+y", -RAMP_W/2, RAMP_W/2, HOLD_Z, HOLD_Z+RAMP_H)
    d.cut("hold", "ceil", *WELL)
    d.cut("street", "floor", *WELL)
    d.door("door_gallery", "gallery", "hold", "y", 19.92, 2.6, HOLD_Z, 2.0, 2.5, "harrow", airtight=True)
    d.door("door_engine", "engine", "street", "y", -46.08, 0, 0, 1.6, 2.4, "volt", airtight=True)
    d.door("door_tower", "street", "stairs", "y", 56.88, -3.15, 0, 1.1, 2.1, "patch", 1)
    ship.solid((3.1, 63.08, BRIDGE_Z-.06), (1.0, .5, .12), kind="floor")
    d.door("door_bridge", "stairs", "bridge", "y", 63.08, 3.1, BRIDGE_Z, 1.0, 2.05, "calloway", -1)
    for r in SHEDS:
        lo, hi = ("street", r.name) if r.side > 0 else (r.name, "street")
        d.door("door_"+r.name, lo, hi, "x", r.side*4.08, r.door, 0, r.dw, r.dh, r.style, 1 if r.door < (r.y0+r.y1)/2 else -1, port=r.dw < 1.6)
        shed_windows(ship, d, r)
    skylights(ship, d)
    bridge_windows(ship, d)
    d.build()
    hold(ship, sh, Fit(ship, "hold", (-8.0, 8.0), (20.0, BOW-.16), (HOLD_Z, HOLD_TOP)))
    gallery(ship, sh, Fit(ship, "gallery", (-G[0], G[0]), (G[1], G[2]), (HOLD_Z, G[3])))
    street(ship, sh)
    engine_room(ship, sh, Fit(ship, "engine", (-e[0], e[0]), (e[1], e[2]), (0, e[3])))
    stairs(ship, sh)
    bridge(ship, sh, Fit(ship, "bridge", (-hw, hw), (y0, y1), (BRIDGE_Z, top)))
    for r in SHEDS:
        globals()["room_"+r.name](ship, sh, fits[r.name], r)


# ---------------------------------------------------------------- openings
def shed_windows(ship, d, r):
    ins = ship.inside
    out = "+x" if r.side > 0 else "-x"
    near = "-x" if r.side > 0 else "+x"
    for c, w, z, h in windows(r):
        d.cut(r.name, out, c-w/2, c+w/2, z, z+h)
        ins.join(reveal(r.side*r.depth, r.side*(r.depth+.3), c, z+h/2, w, h, "wood" if r.roof != "glass" else pal(W.CREAM)))
        ins.join(P.ring(P.rounded(w+.18, h+.18, .02), P.rounded(w, h, .02), 0, .03, STEEL).moved(
            np.array([[0, 0, -r.side, r.side*r.depth], [-r.side, 0, 0, c], [0, 1, 0, z+h/2], [0, 0, 0, 1.0]])))
        ship.solid((r.side*(r.depth+.1), c, z+h/2), (.1, w, h))
    for c, w, z, h in fronts(r):                             # shop windows on the street
        d.cut(r.name, near, c-w/2, c+w/2, z, z+h)
        d.cut("street", "+x" if r.side > 0 else "-x", c-w/2, c+w/2, z, z+h)
        m = P.window(w+.12, h+.12, "wood" if r.style != "ostrell" else STEEL, "glassclear", .24, .03, .06)
        ins.join(m.moved(np.array([[0, 0, 1, r.side*4.08], [1, 0, 0, c], [0, 1, 0, z+h/2], [0, 0, 0, 1.0]])))
        ship.solid((r.side*4.08, c, z+h/2), (.08, w, h))


def skylights(ship, d):
    a, b, c = STREET
    ins, n = ship.inside, 11
    for k in range(n):
        y0 = a+(b-a)*k/n
        L = (b-a)/n
        for sg in (-1, 1):
            x0, x1 = sorted((sg*.7, sg*2.9))
            p, q = y0+1.4, y0+L-1.4
            d.cut("street", "ceil", x0, x1, p, q)
            ring = P.ring([(x0-.1, p-.1), (x1+.1, p-.1), (x1+.1, q+.1), (x0-.1, q+.1)], [(x0, p), (x1, p), (x1, q), (x0, q)], c-.04, c+.32, YELLOW if k % 3 else "wood")
            ins.join(ring)
            for j in (1, 2, 3):
                ins.join(P.box(x1-x0, .06, .06, YELLOW if k % 3 else "wood", 0, ((x0+x1)/2, p+(q-p)*j/4, c)))
    r = next(r for r in SHEDS if r.roof == "glass")          # the greenhouse is all sky
    x0, x1 = -r.depth+.4, -4.6
    d.cut(r.name, "ceil", x0, x1, r.y0+.4, r.y1-.4)
    for k in range(8):
        ins.join(P.box(x1-x0, .08, .16, pal(W.CREAM), 0, ((x0+x1)/2, r.y0+.4+(r.y1-r.y0-.8)*k/7, r.h)))


def bridge_windows(ship, d):
    hw, y0, y1, top = BRIDGE
    z0, z1 = BRIDGE_Z+.95, 11.45
    d.cut("bridge", "+y", -hw+.35, hw-.35, z0, z1)
    ship.solid((0, y1+.1, (z0+z1)/2), (2*hw, .1, z1-z0))
    for sg, w in ((1, "+x"), (-1, "-x")):
        d.cut("bridge", w, y0+1.75, y1-.3, z0, z1)
        ship.solid((sg*(hw+.1), (y0+y1)/2, (z0+z1)/2), (.1, y1-y0, z1-z0))
    sill = P.box(2*hw, .36, .06, "wood", .01, (0, y1+.17, z0-.03)).join(P.box(2*hw, .36, .06, DARK, .01, (0, y1+.17, z1+.03)))
    for sg in (-1, 1):
        for z, m in ((z0-.03, "wood"), (z1+.03, DARK)):
            sill.join(P.box(.36, y1-y0-1.9, .06, m, .01, (sg*(hw+.17), (y0+y1)/2+.75, z)))
    ship.inside.join(sill)


# ---------------------------------------------------------------- pieces only this ship has
def rug(w, d, c):
    return P.box(w, d, .02, pal(c, .97), 0, (0, 0, .012)).join(P.box(w-.3, d-.3, .01, pal(W.CREAM, .97), 0, (0, 0, .024))).join(P.box(w-.42, d-.42, .01, pal(c, .97), 0, (0, 0, .028)))


def cloth(m, v, faces, mat, smooth=False):
    """A sheet seen from both sides: the back lies 6 mm behind the front."""
    p = np.asarray(v, float)
    n = np.cross(p[faces[0][1]]-p[faces[0][0]], p[faces[0][2]]-p[faces[0][0]])
    m.add(p, faces, mat, smooth=smooth)
    return m.add(p-n/np.linalg.norm(n)*.006, [f[::-1] for f in faces], mat, smooth=smooth)


def long_seat(w=1.8, c="wood"):
    """Bench without a back."""
    m = P.box(w, .36, .05, c, .01, (0, 0, .45))
    for s in (-1, 1):
        m.join(P.box(.06, .3, .43, YELLOW, .01, (s*(w/2-.2), 0, .215)))
    return m


def frame(ship, x0, x1, y, z0, z1, mat=YELLOW, r=.09):
    """Welded portal frame against walls and ceiling."""
    ship.inside.join(P.tube([(x0+r, y, z0), (x0+r, y, z1-r), (x1-r, y, z1-r), (x1-r, y, z1-r-.01), (x1-r, y, z0)], r, mat, 6))


def cot(c):
    """Clinic bed, along Y, head at +Y."""
    m = P.box(.86, 2.0, .1, STEEL, .02, (0, 0, .5)).join(P.box(.8, 1.94, .14, SKIN, .05, (0, 0, .62)))
    m.join(P.box(.84, 1.2, .05, pal(c, .95), .02, (0, -.35, .7))).join(P.box(.5, .32, .1, pal(W.CREAM, .9), .04, (0, .75, .73)))
    for x in (-.38, .38):
        for y in (-.9, .9):
            m.join(P.rod((x, y, 0), (x, y, .5), .025, STEEL, 6))
    return m.join(P.tube([(-.42, 1.0, .5), (-.42, 1.0, 1.05), (.42, 1.0, 1.05), (.42, 1.0, .5)], .02, STEEL, 6, .1))


def drape(w, h, c, seed=0):
    """Hanging cloth on XZ, top at z = h, seen from both sides."""
    n = max(4, int(w/.12))
    v = [(-w/2+w*k/n, .05*math.sin(k*1.7+seed), z) for z in (.12, h) for k in range(n+1)]
    f = [(k, k+1, n+2+k, n+1+k) for k in range(n)]
    m = cloth(Mesh(), v, f, pal(c, .95), True)
    return m.join(P.rod((-w/2, 0, h), (w/2, 0, h), .018, STEEL, 6))


def big_tank(r, L, c, bands=3):
    """Tank on its side along Y on cradles, bottom near z = 0.4."""
    m = P.lathe([(0, 0), (r*.7, .12), (r, .5), (r, L-.5), (r*.7, L-.12), (0, L)], pal(c, .5), 24).turned("x", -90).at(0, -L/2, r+.4)
    for k in range(bands):
        y = -L/2+.8+(L-1.6)*k/(bands-1)
        m.join(P.lathe([(r, -.06), (r+.05, 0), (r, .06)], STEEL, 24).turned("x", 90).at(0, y, r+.4))
        m.join(P.box(r*1.5, .2, r*.7, YELLOW, .02, (0, y, r*.35)))
    return m


def hold(ship, sh, f):
    ins, z = ship.inside, HOLD_Z
    for k in range(8):
        y = 21.5+k*6.2
        frame(ship, -8, 8, y, z, HOLD_TOP, YELLOW if k % 3 else pal(W.RUST), .16)
        if k % 2 == 0:
            for sg in (-1, 1):
                ins.join(P.rod((sg*7.8, y, z+5.4), (sg*5.4, y, HOLD_TOP-.2), .09, YELLOW, 6))
    for sg in (-1, 1):                                       # the hold is lined with other ships
        for k in range(9):
            y0, y1 = 20+(BOW-.16-20)*k/9, 20+(BOW-.16-20)*(k+1)/9
            nm = ("grey", "green", "mixed", "orange", "cream", "slate", "yellow", "bone", "mixed")[(k*2+(sg > 0)*3) % 9]
            ins.join(wall_x(sh, nm, sg*7.985, -sg, y0, y1, z, z+3.9 if k % 3 else HOLD_TOP-.3))
    # stair to the Street
    W.stair(ship, (STAIR[2], STAIR[1], z), (STAIR[2], STAIR[0], 0), 1.4)
    well(ship)
    for k in range(3):                                       # legs under the stair
        y = 41-k*4.6
        h = 12.2*(STAIR[1]-y)/(STAIR[1]-STAIR[0])
        for sg in (-1, 1):
            ins.join(P.rod((STAIR[2]+sg*.6, y, z), (STAIR[2]+sg*.6, y, z+h-.2), .06, YELLOW, 6))
        ship.solid((STAIR[2], y, z+min(h, 2)/2), (1.3, .15, min(h, 2.0)))
    # cargo: slots painted on the floor in blocks, a few stacks left standing
    cols = (W.GREEN, W.ORANGE, W.CREAM, W.BLUE, W.SLATE)
    n = 0
    for bx, by, nx, ny in ((3.2, 48, 3, 4), (3.2, 40, 3, 4), (3.2, 32, 3, 4), (-7.0, 48, 2, 4), (-7.0, 40, 2, 4), (-7.0, 32, 2, 4)):
        w, l = nx*1.4+.2, ny*1.4+.2
        o = P.ring([(bx-.2, by-.2), (bx+w, by-.2), (bx+w, by+l), (bx-.2, by+l)], [(bx-.1, by-.1), (bx+w-.1, by-.1), (bx+w-.1, by+l-.1), (bx-.1, by+l-.1)], z+.002, z+.012, YELLOW)
        ins.join(o)
        for i in range(nx):
            for j in range(ny):
                p = (bx+.7+i*1.4, by+.7+j*1.4, z)
                n += 1
                if (i*5+j*3+int(by)) % 7 < 3 and abs(bx) > 3.3 or (by == 32 and i == 2):
                    ins.join(P.crate(cols[n % 5]).at(*p))
                    hh = 1.2
                    if n % 2:
                        ins.join(P.crate(cols[(n+2) % 5]).turned("z", 4).at(p[0], p[1], z+1.19))
                        hh = 2.4
                    ship.solid((p[0], p[1], z+hh/2), (1.2, 1.2, hh), kind="furniture")
                else:
                    ship.crate_slot(p)
    f.wall(W.shelf(3.2, 2.6, .8, 3, 4), "-y", -3.5, 3.2, .8, 2.6)
    f.wall(W.bench(2.2, 5), "-y", 5.6, 2.2, .7, 1.0)
    for k in range(5):
        f.at(W.drum((W.ORANGE, W.BLUE, W.RUST, W.GREYP, W.GREEN)[k]), 7.3-(k % 2)*.7, 22.4+k*.65, 0, (.6, .6, .9))
    f.wall(W.machine(1.6, .7, 2.0, pal(W.OCHRE), 4), "+x", 28.5, 1.6, .7, 2.1)
    f.term("scanner", "+x", 28.5, .9)
    ins.join(sh.plate("scanner").turned("z", -90).at(7.93, 28.5, z+2.7))
    ins.join(W.pipes([(7.5, 20.4, -5.0), (7.5, 64, -5.0)], 4, .09, .28, 1, (0, 0, -1)))
    ins.join(W.pipes([(-7.5, 20.4, -5.0), (-7.5, 64, -5.0)], 3, .11, .3, 3, (0, 0, -1)))
    ins.join(sh.plate("ask").at(0, BOW-.24, z+6.6))
    f.at(P.box(.3, .3, 1.1, YELLOW, .02, (0, 0, .55)).join(P.box(.26, .04, .3, RED, .01, (0, -.16, .9))), 5.0, 64.2, 0, (.3, .3, 1.1))
    ship.term("term_ramp", (4.7, 63.8, z+1.0), "door_ramp", (0, -1, 0))
    ins.join(P.box(.5, 40, .5, YELLOW, .02, (2.4, 43, HOLD_TOP-.5)))   # overhead hoist
    ins.join(W.winch(1.2, .3, RED).turned("x", 180).at(2.4, 52, HOLD_TOP-.75)).join(W.hook(1.4).at(2.4, 52, HOLD_TOP-1.5))
    for k in range(6):
        for sg in (-1, 1):
            W.light(ship, f"hold_{k}_{'r' if sg > 0 else 'l'}", sg*5.4, 24.6+k*7.4, HOLD_TOP-.02, k % 2 == 0, 2.6, 13, 1.6)


def well(ship):
    """The shaft between the hold's ceiling and the Street, with a rail round the top."""
    ins = ship.inside
    x0, x1, y0, y1 = WELL
    z0, z1 = HOLD_TOP, 0.0
    ins.add([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], [(0, 1, 2, 3)], "ribbed")
    ins.add([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], [(3, 2, 1, 0)], "ribbed")
    ins.add([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(3, 2, 1, 0)], "ribbed")
    ins.add([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], [(0, 1, 2, 3)], "ribbed")
    ym, h = (y0+y1)/2, z1-z0-.14
    for x in (x0-.06, x1+.06):
        ship.solid((x, ym, z0+h/2), (.1, y1-y0, h))
    ship.solid(((x0+x1)/2, y1+.06, z0+h/2), (x1-x0, .1, h))
    ship.solid(((x0+x1)/2, y0-.06, z0+h/2), (x1-x0, .1, h))
    ins.join(P.rail([(x1+.05, y0+.1, 1.05), (x1+.05, y0+3.4, 1.05), (x1+.05, y0+6.8, 1.05), (x1+.05, y1+.05, 1.05), (x0+.1, y1+.05, 1.05)], .025, YELLOW, True, 0))
    ins.join(P.tube([(x1+.05, y0+.1, .55), (x1+.05, y1+.05, .55), (x0+.1, y1+.05, .55)], .018, YELLOW, 6))
    ship.solid((x1+.05, ym+.05, .55), (.06, y1-y0-.1, 1.1))
    ship.solid(((x0+x1)/2, y1+.05, .55), (x1-x0, .06, 1.1))


def gallery(ship, sh, f):
    ins, z = ship.inside, HOLD_Z
    for k in range(6):
        frame(ship, f.x[0], f.x[1], f.y[0]+1.2+k*6.2, z, f.z[1], YELLOW if k % 2 else STEEL, .11)
    for k, c in enumerate((W.CREAM, W.ORANGE, W.GREYP)):
        y = -9.4+k*8.6
        f.at(big_tank(1.55, 6.8, c), -4.6, y, 0, (3.2, 6.9, 3.4))
    ins.join(W.pipes([(-2.7, -13, z+3.7), (-2.7, 18, z+3.7)], 4, .08, .24, 2, (1, 0, 0)))
    for y, use, c, w, h in ((-9.5, "tanks", W.OCHRE, 2.6, 2.4), (-2.5, "cooler", W.TEAL, 3.4, 2.9), (6.0, "shield", W.SLATE, 3.4, 3.0), (13.6, "air_plant", W.CREAM, 3.0, 2.6)):
        f.wall(W.machine(w, 1.3, h, pal(c), int(y)+20), "+x", y, w, 1.35, h)
        f.term(use, "+x", y, 1.55)
        ins.join(sh.plate(use).turned("z", -90).at(6.33, y, z+h+.75))
        for s in (-1, 1):
            ins.join(W.pipes([(5.6, y+s*w*.32, z+h-.1), (5.6, y+s*w*.32, f.z[1]-.05)], 2, .08, .22, int(y+9) % 6, (0, 1, 0)))
    f.wall(W.bench(2.0, 9), "-y", 0, 2.0, .7, 1.0)
    for k in range(6):
        W.light(ship, f"gallery_{k}", 1.2, -11.5+k*5.6, f.z[1], k % 2 == 1, 1.5, 9, 1.2)


def street(ship, sh):
    ins = ship.inside
    a, b, c = STREET
    for r in SHEDS:                                          # each shed keeps its own shop front
        near = r.side*(4.0-.015)
        holes = [(q-w/2-.06, q+w/2+.06, z-.06, z+h+.06) for q, w, z, h in fronts(r)]
        holes.append((r.door-r.dw/2-.1, r.door+r.dw/2+.1, 0, r.dh+.1))
        ins.join(wall_x(sh, r.front, near, -r.side, r.y0-.2, r.y1+.2, 0, 3.7, holes))
        s = r.side
        ins.join(P.box(.1, r.y1-r.y0+.4, .12, YELLOW if r.front != "yellow" else DARK, 0, (s*3.95, (r.y0+r.y1)/2, 3.74)))
        for y in (r.y0-.2, r.y1+.2):
            ins.join(P.tube([(s*3.88, y, 0), (s*3.88, y, c-.1)], .09, YELLOW, 6))
        ins.join(sh.plate("sign_"+r.name).turned("z", -90*s).at(s*3.88, r.door, r.dh+.62 if r.dh < 2.5 else 3.36))
        ins.join(P.box(.05, 3.1, .74, DARK, .01, (s*3.92, r.door, r.dh+.62 if r.dh < 2.5 else 3.36)))
        for q, w, z, h in fronts(r):                         # awning over each shop window
            m = Mesh()
            n = 6
            for k in range(n):
                y0, y1 = q-w/2-.25+(w+.5)*k/n, q-w/2-.25+(w+.5)*(k+1)/n
                col = pal(r.awning if k % 2 else W.CREAM, .9)
                v = [(s*3.97, y0, z+h+.62), (s*3.97, y1, z+h+.62), (s*3.1, y1, z+h+.22), (s*3.1, y0, z+h+.22), (s*3.1, y1, z+h+.05), (s*3.1, y0, z+h+.05)]
                cloth(m, v[:4], [(0, 1, 2, 3)], col)
                cloth(m, v[2:], [(1, 0, 2, 3)], col)
            ins.join(m)
            ins.join(P.rod((s*3.1, q-w/2-.25, z+h+.22), (s*3.1, q+w/2+.25, z+h+.22), .015, STEEL, 5))
        solid_y = [q for q, *_ in fronts(r)]
        for k, q in enumerate(solid_y):                      # something under each window
            x = s*3.62
            if r.side < 0 and WELL[2]-1.2 < q < WELL[3]+1.2:
                continue
            if (k+int(r.y0)) % 2:
                ins.join(long_seat(1.7).turned("z", 90).at(x, q, 0))
                ship.solid((x, q, .24), (.38, 1.7, .48), kind="furniture")
            else:
                ins.join(P.box(.42, 1.6, .44, pal(r.awning, .8), .02, (x, q, .22)))
                for j in range(4):
                    ins.join(W.plant(1.25, j+int(q) % 4).at(x, q-.6+j*.4, .2))
                ship.solid((x, q, .22), (.42, 1.6, .44), kind="furniture")
    for s in (1, -1):                                        # whatever plate was left, between the sheds
        e = a
        for r in sorted((r for r in SHEDS if r.side == s), key=lambda r: r.y0)+[None]:
            q = r.y0-.2 if r else b
            if q-e > .3:
                n = max(1, round((q-e)/5))
                for k in range(n):
                    nm = ("mixed", "bone", "slate", "cream")[(k+int(e)) % 4]
                    ins.join(wall_x(sh, nm, s*3.985, -s, e+(q-e)*k/n, e+(q-e)*(k+1)/n, 0, 3.7))
            e = r.y1+.2 if r else b
    rng = np.random.default_rng(9)
    for k in range(70):                                      # deck plates replaced one at a time
        w, l = rng.uniform(.8, 2.2, 2)
        x, y = rng.uniform(-3.4, 3.4-w), rng.uniform(a+1, b-3)
        if x < WELL[1]+.3 and WELL[2]-3 < y < WELL[3]+.4:
            continue
        ins.join(P.box(w, l, .012, ("plate", "grate", pal(W.SLATE, .6, .3), pal(W.RUST, .75, .2), pal("#8A8478", .7), "wood")[k % 6], 0, (x+w/2, y+l/2, .003+.0002*(k % 9))))
    for x in (1.55,):
        ins.join(P.box(.07, b-a-1, .012, pal(W.CREAM, .8), 0, (x, (a+b)/2, .009)))
    # the gaps between sheds: lockers, taps, a noticeboard, bottles
    for y, s, m, w, h in ((8.5, 1, W.locker(.9, 2.0, .4, pal(W.RUST), 2), .9, 2.0), (-6.9, 1, W.shelf(.9, 2.0, .35, 6), .9, 2.0), (20.8, 1, W.machine(1.0, .4, 1.9, pal(W.TEAL), 2), 1.0, 1.9),
                          (1.5, -1, W.locker(.9, 2.0, .4, pal(W.BLUE), 2), .9, 2.0)):
        ins.join(m, chain(T(s*3.95, y, 0), rot("z", -90*s)))
        ship.solid((s*3.75, y, h/2), (.4, w, h), kind="furniture")
    ins.join(P.box(.06, 4.4, 1.5, "wood", .01, (3.95, -38.5, 1.75)))
    rng = np.random.default_rng(4)
    for k in range(26):
        q = (rng.uniform(-40.4, -36.6), rng.uniform(1.2, 2.3))
        ins.join(P.box(.01, rng.uniform(.14, .3), rng.uniform(.18, .32), pal((W.CREAM, W.ORANGE, W.GREEN, "#E4DDD2")[k % 4], .9), 0, (3.91-.002*k/26, q[0], q[1])))
    ship.term("term_board", (3.7, -38.5, 1.5), "job_board", (-1, 0, 0))
    # welded portals, one crooked yellow family from end to end
    busy = [r.door for r in SHEDS]+[q for r in SHEDS for q, *_ in fronts(r)]+[STAIR[0]+k for k in range(1, 10)]
    for k in range(12):
        y = a+.1+(b-a-.2)*k/11
        y = min(np.arange(y-4, y+4, .1), key=lambda t: abs(t-y)+50*max(0, 1.75-min(abs(t-q) for q in busy)))
        y = min(max(y, a+.1), b-.1)
        frame(ship, -4, 4, y, 0, c, YELLOW if k % 3 else pal(W.RUST, .6, .2), .13)
    # tables down the middle, a tree in a cut-down tank, bikes and carts
    for k, y in enumerate((-41, -30, -18, 18, 48)):
        x = .2 if k % 2 else -.3
        ins.join(P.cyl(1.0, .5, pal((W.ORANGE, W.CREAM, W.TEAL)[k % 3], .6), 20, bevel=.03).at(x, y, 0))
        for j in range(5):
            ins.join(W.plant(2.6 if j == 0 else 1.7, k*3+j).at(x+.55*math.cos(j*1.5)*(j > 0), y+.55*math.sin(j*1.5)*(j > 0), .2))
        ship.solid((x, y, .4), (1.7, 1.7, .8), kind="furniture")
    for k, y in enumerate((-35.5, -24, -2, 7.5, 40.5)):
        x = (-1, 1)[k % 2]*.7
        ins.join(W.table(1.6, .8).at(x, y, 0))
        ship.solid((x, y, .4), (1.6, .8, .8), kind="furniture")
        for j, (dx, dy) in enumerate(((-.5, -.75), (.5, -.75), (-.5, .75), (.5, .75))):
            ins.join(W.stool((W.ORANGE, W.GREEN, W.BLUE, W.CREAM)[(k+j) % 4]).at(x+dx, y+dy, 0))
            ship.solid((x+dx, y+dy, .23), (.32, .32, .46), kind="furniture")
        for j in range(3):
            ins.join(P.cyl(.036, .08, pal((W.ORANGE, W.CREAM, W.BLUE)[j], .4), 8).at(x-.4+j*.35, y+.1*(j-1), .765))
    ins.join(rug(3.0, 4.2, W.RUST).at(0, 7.5, 0))
    # strings of bulbs and bunting, pipes under the eaves
    for k in range(12):
        y = a+3+(b-a-6)*k/11
        p = [(-3.9+7.8*j/12, y+math.sin(k)*1.2*j/12, c-.55-.75*math.sin(math.pi*j/12)) for j in range(13)]
        ins.join(P.tube(p, .012, BLACK, 4))
        for j, q in enumerate(p[1:-1]):
            if k % 2:
                ins.join(P.cyl(.05, .11, "lightwarm", 6).at(q[0], q[1], q[2]-.12))
            else:
                col = pal((W.ORANGE, W.GREEN, W.CREAM, W.BLUE)[j % 4], .95)
                v = [(q[0]-.16, q[1], q[2]), (q[0]+.16, q[1], q[2]), (q[0], q[1], q[2]-.36)]
                cloth(ins, v, [(0, 1, 2)], col)
        ship.lamp(f"light_street_{k+1}", (0, y, 3.7), "#FFC98A", 2.0, 11)
    for s in (-1, 1):
        ins.join(W.pipes([(s*3.72, a+.3, 4.75), (s*3.72, b-.3, 4.75)], 3, .07, .2, 1+s, (0, 0, -1)))
    # signs across the way
    for y, n in ((30.0, "way_fore"), (-13.0, "way_aft")):
        for t in (0, 180):
            nm = n if t == 0 else {"way_fore": "way_aft", "way_aft": "way_fore"}[n]
            ins.join(sh.plate(nm).turned("z", t).at(1.2, y-.03 if t == 0 else y+.03, 3.55))
        ins.join(P.box(3.3, .05, .56, DARK, .01, (1.2, y, 3.55)))
        for x in (-.2, 2.6):
            ins.join(P.rod((x, y, 3.8), (x, y, c), .012, STEEL, 5))
    ins.join(sh.plate("name", 6.4, .76).at(0, b-.04, 4.35))
    ins.join(sh.plate("engine").turned("z", 180).at(0, a+.04, 3.1))


def engine_room(ship, sh, f):
    ins = ship.inside
    x0, x1 = f.x
    y0, y1 = f.y
    for k in range(4):
        frame(ship, x0, x1, y0+1.4+k*4.4, 0, f.z[1], YELLOW if k % 2 else pal(W.RUST), .14)
    big = W.reactor(1.5, 3.6)
    f.at(big, 0, -56.4, 180, (4.2, 3.2, 3.7))
    ins.join(P.rail([(-2.6, -54.2, 1.05), (2.6, -54.2, 1.05), (2.6, -58.4, 1.05), (-2.6, -58.4, 1.05), (-2.6, -54.2, 1.05)], .025, YELLOW, True, 0))
    ship.solid((0, -54.2, .5), (5.2, .06, 1.0))
    ship.term("term_reactor", (0, -54.2, 1.1), "reactor", (0, 1, 0))
    for sg in (-1, 1):                                       # feed tanks for the big bells
        f.at(big_tank(1.0, 5.0, W.ORANGE if sg > 0 else W.CREAM), sg*6.4, -59.2, 0, (2.2, 5.1, 2.5))
        ins.join(W.pipes([(sg*6.4, -59, 2.3), (sg*6.4, -59, 4.6), (sg*3.5, -59, 4.6), (sg*3.5, y0+.1, 4.6)], 3, .12, .34, sg+1, (0, 0, 1)))
    f.wall(W.machine(3.4, 1.0, 2.8, pal(W.SLATE), 11), "+x", -52.6, 3.4, 1.05, 2.8)
    f.term("long_drive", "+x", -52.6, 1.25)
    f.wall(W.machine(3.4, 1.0, 2.6, pal(W.OCHRE), 12), "-x", -52.6, 3.4, 1.05, 2.6)
    f.term("engines", "-x", -52.6, 1.25)
    ins.join(sh.plate("drive").turned("z", -90).at(x1-.05, -52.6, 3.4)).join(sh.plate("engines").turned("z", 90).at(x0+.05, -52.6, 3.4))
    f.at(P.seat(YELLOW, pal(W.GREEN, .9), "canvas"), 4.6, -48.4, 0, (.56, .56, .6))
    ship.seat("seat_engineer", (4.6, -48.4, .52), (4.6, -48.3, 1.24), "engineer")
    f.at(W.console(2.0, pal(W.TEAL), seed=6), 4.6, -47.6, 0, (2.0, .5, .8))
    for k in range(2):
        W.screen(ship, f"engine_{k+1}", 4.2+k*.8, -47.35, .98, 20, 8-16*k, .42)
    f.wall(W.bench(2.4, 7), "+y", -4.4, 2.4, .7, 1.0)
    f.wall(W.shelf(1.6, 2.4, .5, 12, 5), "-x", -48.0, 1.6, .5, 2.4)
    f.term("power", "+y", 2.0, .4)
    ins.join(P.box(.8, .16, 1.1, pal(W.OCHRE), .02, (2.0, y1-.1, 1.5)))
    for k in range(6):
        ins.join(P.box(.08, .05, .12, (RED, BLACK)[k % 2], .01, (1.75+(k % 3)*.25, y1-.2, 1.3+.35*(k//3))))
    for k, (x, y) in enumerate(((-4, -49.5), (4, -49.5), (-4.5, -55), (4.5, -55), (0, -60.4))):
        W.light(ship, f"engine_{k}", x, y, f.z[1], k % 2 == 0, 2.2, 10, 1.5)


def stairs(ship, sh):
    ins = ship.inside
    y0, y1, h = TOWER
    A, B, w = y0+1.15, y1-1.5, 1.5
    x = 2.5
    # three flights; landings at 3 m to starboard and 6 m to port, then the bridge deck
    W.stair(ship, (-x, A, 0), (x, A, 3), w)
    W.stair(ship, (x, B, 3), (-x, B, 6), w)
    W.stair(ship, (-x, A, 6), (x, A, 9), w)
    for x0, x1, z in ((x, 4, 3), (-4, -x, 6), (x, 4, 9)):
        ins.join(P.box(x1-x0, y1-y0, .1, "grate", 0, ((x0+x1)/2, (y0+y1)/2, z-.05)))
        ship.solid(((x0+x1)/2, (y0+y1)/2, z-.06), (x1-x0, y1-y0, .12), kind="floor")
        e = x0 if x0 > 0 else x1
        for ya, yb in ((A+w/2+.05, B-w/2-.05),) if z < 9 else ((A+w/2+.05, y1-.05),):
            ins.join(P.rail([(e, ya, z+1.05), (e, yb, z+1.05)], .022, YELLOW, True, z))
            ins.join(P.rod((e, ya, z+.55), (e, yb, z+.55), .016, YELLOW, 6))
            ship.solid((e, (ya+yb)/2, z+.52), (.05, yb-ya, 1.04))
    for k in range(5):                                       # paint, posters, and pots on the landings
        ins.join(P.box(1.0, .02, .7, pal((W.ORANGE, W.CREAM, W.TEAL, W.OCHRE, W.BLUE)[k], .9), 0, (-3+k*1.4, y1-.03, 1.7+(k % 3)*2.6)))
    ins.join(W.plant(2.0, 2).at(3.6, y1-.4, 3)).join(W.plant(2.2, 5).at(-3.6, y1-.4, 6)).join(W.plant(1.8, 7).at(-3.5, y1-.5, 0))
    ins.join(sh.plate("bridge").at(-.4, y1-.04, 2.6)).join(sh.plate("bridge").at(1.2, y1-.04, 10.6))
    ins.join(W.pipes([(-3.8, y0+.2, .1), (-3.8, y0+.2, h-.1)], 3, .07, .2, 0, (1, 0, 0)))
    for k, (px, z) in enumerate(((0, 2.9), (0, 5.8), (0, h), (3, 5.9))):
        if k in (2, 3):
            W.light(ship, f"stairs_{k}", px, (y0+y1)/2, z if k == 2 else h, True, 2.4, 13)
        else:
            ship.lamp(f"light_stairs_{k}", (px-3.2*(k == 0), y0+3.2, z+.6), "#FFC98A", 1.0, 8)


def bridge(ship, sh, f):
    ins, z = ship.inside, BRIDGE_Z
    hw, y0, y1, top = BRIDGE
    W.helm(ship, 0, 70.0, z, lift=.4, style=(YELLOW, "leather", "leather"))
    for sg, role, c in ((-1, "gunner", W.TEAL), (1, "scanner", W.ORANGE)):
        x = sg*2.9
        f.at(P.seat(STEEL, pal(c, .9), "canvas"), x, 69.6, 0, (.56, .56, .6))
        ship.seat("seat_"+role, (x, 69.6, z+.52), (x, 69.7, z+1.24), {"gunner": "gunner", "scanner": "scanner"}[role])
        f.at(W.console(1.8, pal(c), seed=8+sg), x, 70.4, 0, (1.8, .5, .8))
        for k in range(2):
            W.screen(ship, f"{role}_{k+1}", x-.42+k*.84, 70.62, z+.95, 24, 10-20*k, .36)
    ship.term("term_crane", (-3.4, 70.2, z+.9), "crane", (0, -1, 0))
    f.at(W.table(2.4, 1.3), -1.2, 66.2, 0, (2.4, 1.3, .8))   # chart table
    ins.join(P.box(2.0, 1.0, .02, pal("#7E9A86", .8), 0, (-1.2, 66.2, z+.78)))
    for k in range(6):
        ins.join(P.box(.2+.05*k, .26, .01, pal((W.CREAM, "#E4DDD2")[k % 2], .9), 0, (-2+k*.33, 66.0+.12*(k % 3), z+.795+k*.002)))
    ins.join(P.cyl(.04, .09, pal(W.ORANGE), 10).at(-.3, 66.5, z+.79))
    ins.join(rug(3.4, 2.4, W.RUST).at(-1.2, 66.2, z))
    f.wall(W.locker(1.2, 1.95, .45, pal(W.GREEN), 2), "-y", -4.2, 1.2, .46, 1.95)
    f.wall(W.shelf(1.6, 1.9, .4, 21), "-y", -2.5, 1.6, .4, 1.9)
    f.wall(W.galley(1.2, pal(W.BLUE)), "-y", -.6, 1.2, .56, 1.0)
    f.term("locker", "-y", -4.2, .7)
    ins.join(P.extinguisher().turned("z", 180).at(1.6, y0+.12, z+.4))
    ins.join(W.plant(1.6, 4).at(4.5, 71.4, z)).join(W.plant(1.3, 3).at(-4.6, 71.5, z))
    for k in range(7):                                       # hanging charms, one for each year aboard
        x = -3+k
        ins.join(P.rod((x, y1-.4, top), (x, y1-.4, top-.12-.03*(k % 3)), .003, BLACK, 4))
        ins.join(P.box(.07, .01, .09, pal((W.ORANGE, W.CREAM, W.BLUE, W.GREEN)[k % 4]), .003, (x, y1-.4, top-.17-.03*(k % 3))))
    ins.join(W.pipes([(-4.9, y0+.2, top-.1), (-4.9, y1-.2, top-.1)], 3, .04, .12, 0, (1, 0, 0)))
    for y in (65.6, 69):
        frame(ship, -hw, hw, y, z, top, YELLOW, .07)
    W.light(ship, "bridge_1", -1.2, 66.2, top, True, 1.3, 7)
    W.light(ship, "bridge_2", 2.6, 66.2, top, True, 1.0, 7)
    W.light(ship, "bridge_3", 0, 69.4, top, False, .6, 6, 1.6, 90)


# ---------------------------------------------------------------- the sheds
def lights(ship, f, r, nx=2, warm=True, energy=1.3, strip=0):
    n = max(2, int((r.y1-r.y0)/6))
    for i in range(nx):
        for k in range(n):
            x = f.x[0]+(f.x[1]-f.x[0])*(i+.5)/nx
            W.light(ship, f"{r.name}_{i}{k}", x, r.y0+(r.y1-r.y0)*(k+.5)/n, r.h, warm, energy, 7.5, strip)


def walls(r):
    """Far wall and street wall names for this side."""
    return ("+x", "-x") if r.side > 0 else ("-x", "+x")


def room_workshop(ship, sh, f, r):
    ins, s = ship.inside, r.side
    far, near = walls(r)
    f.wall(W.bench(3.0, 1), "+y", 7.0, 3.0, .7, 1.0)
    f.wall(W.bench(2.4, 2), "+y", 10.4, 2.4, .7, 1.0)
    f.wall(W.shelf(3.0, 2.8, .6, 5, 5), "-y", 7.0, 3.0, .6, 2.8)
    f.wall(W.shelf(3.0, 2.8, .6, 15, 5), "-y", 10.4, 3.0, .6, 2.8)
    for k in range(4):
        f.wall(W.machine(1.4, .8, 1.0, pal((W.TEAL, W.ORANGE, W.SLATE, W.GREEN)[k]), k+30), far, 41.4+k*3.6, 1.4, .82, 1.0)
    # an engine bell on a stand, half rebuilt
    ins.join(P.bell(1.25, 2.6, .34, COPPER, 7, 32).at(9.2, 47.0, .75))
    for a in range(4):
        c, q = math.cos(a*1.57+.78)*1.3, math.sin(a*1.57+.78)*1.3
        ins.join(P.rod((9.2+c, 47+q, 0), (9.2+c*.8, 47+q*.8, 1.5), .06, YELLOW, 6))
    ins.join(P.ring([(9.2+1.36*math.cos(a), 47+1.36*math.sin(a)) for a in np.linspace(0, 6.283, 25)[:-1]], [(9.2+1.22*math.cos(a), 47+1.22*math.sin(a)) for a in np.linspace(0, 6.283, 25)[:-1]], .66, .78, YELLOW))
    ship.solid((9.2, 47, 1.7), (2.4, 2.4, 3.4), kind="furniture")
    ins.join(P.box(.4, r.y1-r.y0-.4, .4, YELLOW, .02, (9.2, 47, r.h-.5))).join(W.winch(.9, .25, RED).turned("x", 180).at(9.2, 49.6, r.h-.7)).join(W.hook(1.0).at(9.2, 49.6, r.h-1.3))
    for k in range(4):
        f.at(W.drum((W.ORANGE, W.BLUE, W.RUST, W.GREEN)[k]), 5.0+(k % 2)*.65, 53.9-(k//2)*.65, 0, (.6, .6, .9))
    f.at(P.crate(W.ORANGE), 6.2, 41.6, 8, (1.2, 1.2, 1.2))
    f.term("repair_bench", "+y", 7.0, .9)
    f.term("craft", "+y", 10.4, .9)
    lights(ship, f, r, 2, False, 1.8, 1.4)


def room_foundry(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    # two furnaces under the chimneys
    for x, y, h in ((-9.2, 42.5, 3.4), (-11.4, 51.6, 2.8)):
        R = 1.25
        ins.join(P.lathe([(R*1.1, 0), (R*1.1, .3), (R, .35), (R, h-.8), (.62, h), (.62, r.h)], pal(W.RUST, .75, .2), 20).at(x, y, 0))
        for z in (.9, 1.8, h-.9):
            ins.join(P.lathe([(R, -.07), (R+.07, 0), (R, .07)], DARK, 20).at(x, y, z))
        ins.join(P.box(.2, 1.0, .8, DARK, .04, (x+R, y, 1.0))).join(P.box(.06, .74, .52, "lightamber", 0, (x+R+.1, y, 1.0)))
        ship.solid((x, y, 1.5), (2.4, 2.4, 3.0), kind="furniture")
        ship.lamp(f"light_furnace_{int(y)}", (x+R+.8, y, 1.1), "#FF9A4A", 2.2, 7)
    f.term("refine", far, 42.5, 5.9, 1.2)
    # crucible on a hoist, moulds, ingots, anvil
    ins.join(P.lathe([(.35, 0), (.5, .1), (.55, .9)], pal(W.SOOT, .7, .4), 16, True).at(-7.6, 47.2, 1.0)).join(P.cyl(.5, .02, "lightamber", 16).at(-7.6, 47.2, 1.75))
    ins.join(P.tube([(-7.6, 46.6, 1.8), (-7.6, 46.6, 2.4), (-7.6, 47.8, 2.4), (-7.6, 47.8, 1.8)], .04, STEEL, 6, .1)).join(P.rod((-7.6, 47.2, 2.4), (-7.6, 47.2, r.h), .03, STEEL, 5))
    ship.solid((-7.6, 47.2, 1.4), (1.1, 1.1, .9), kind="furniture")
    for k in range(5):
        f.at(P.box(.5, 1.0, .3, pal(W.SOOT, .9), .03, (0, 0, .15)).join(P.box(.3, .8, .02, ("lightamber" if k == 0 else "bare"), 0, (0, 0, .305))), -10.0+k*.75, 47.4-(k % 2)*.2, 0, (.5, 1.0, .34)) if k < 2 else None
    for k in range(18):
        ins.join(P.box(.22, .7, .14, (COPPER, STEEL, BRASS)[k % 3], .02, (-12.6+(k % 3)*.3, 45.4+(k//9)*.9, .1+.16*(k % 9//3))))
    ship.solid((-12.3, 45.8, .3), (.9, 1.7, .6), kind="furniture")
    f.wall(W.shelf(2.4, 2.6, .6, 19, 4), "-y", -11.6, 2.4, .6, 2.6)
    f.at(P.crate(W.RUST), -5.4, 41.5, 12, (1.2, 1.2, 1.2))
    for k in range(4):
        f.at(W.drum((W.SOOT, W.RUST, W.OCHRE, W.SLATE)[k]), -9.4+(k % 2)*.65, 53.9-(k//2)*.65, 0, (.6, .6, .9))
    f.at(P.cyl(.32, .55, "wood", 14).join(P.box(.22, .7, .22, DARK, .04, (0, 0, .68))), -6.6, 51.8, 20, (.6, .6, .8))
    f.wall(W.bench(2.4, 14, "bare"), "+y", -6.6, 2.4, .7, 1.0)
    f.wall(W.shelf(2.8, 2.6, .6, 17, 4), "-y", -6.6, 2.8, .6, 2.6)
    lights(ship, f, r, 2, True, 1.5)


def room_mess(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    f.wall(W.galley(3.4, pal(W.ORANGE)), "+y", 6.4, 3.4, .56, 1.0)
    f.wall(W.galley(2.6, pal(W.TEAL)), "+y", 9.6, 2.6, .56, 1.0)
    f.at(P.box(4.6, .6, .95, "wood", .02, (0, 0, .48)).join(P.box(4.8, .75, .05, "bare", .01, (0, 0, .97))), 7.6, 33.6, 0, (4.8, .75, 1.0))
    for k in range(5):
        ins.join(P.lathe([(.15, 0), (.19, .05), (.19, .22), (.16, .24)], (STEEL, COPPER, RED)[k % 3], 14, True, True).at(5.8+k*.8, 33.6, 1.0))
    for i in range(2):
        for k in range(2):
            x, y = 6.6+i*3.6, 25.4+k*3.6
            f.at(W.table(2.6, .85), x, y, 0, (2.6, .85, .8))
            for sg in (-1, 1):
                f.at(long_seat(2.4), x, y+sg*.78, 0, (2.4, .36, .48))
            for j in range(5):
                ins.join(P.cyl(.1 if j % 2 else .036, .02 if j % 2 else .09, pal((W.CREAM, W.ORANGE, W.BLUE)[j % 3], .4), 10).at(x-1+j*.48, y+(.2 if j % 2 else -.15), .77))
            ins.join(W.plant(.7, i+k).at(x+.1, y, .77))
    ins.join(sh.plate("menu").at(8.0, r.y1-.36, 2.75))
    f.term("food", "+y", 6.4, .8)
    lights(ship, f, r, 2, True, 1.2)


def room_clinic(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    for k in range(3):
        x = 5.4+k*2.1
        f.at(cot((W.TEAL, W.CREAM, W.BLUE)[k]), x, r.y1-1.1, 0, (.9, 2.1, .8))
        ins.join(drape(1.9, 2.1, W.TEAL if k % 2 else W.CREAM, k).turned("z", 90).at(x+1.05, r.y1-1.1, 0))
        ins.join(P.box(.4, .06, .3, DARK, .01, (x, r.y1-.05, 1.6))).join(P.box(.32, .01, .22, "lightgreen", 0, (x, r.y1-.085, 1.6)))
        ship.term(f"term_bed_{k+1}", (x, r.y1-1.9, .8), "medical_bed", (0, -1, 0))
    f.wall(W.galley(2.8, pal(W.CREAM)), "-y", 7.4, 2.8, .56, 1.0)
    f.wall(W.locker(1.4, 2.0, .45, pal("#E4DDD2"), 2), "-y", 5.0, 1.4, .46, 2.0)
    f.wall(W.machine(1.4, .6, 1.7, pal(W.CREAM), 41), far, 12.6, 1.4, .62, 1.8)
    f.at(P.cyl(.35, .06, STEEL, 14).join(P.cyl(.04, .5, STEEL, 8)).join(P.cyl(.2, .08, pal(W.TEAL, .9), 14, bevel=.02).at(z=.5)), 8.8, 14.6, 0, (.4, .4, .5))
    ins.join(P.cyl(.5, .1, pal("#E4DDD2"), 18).at(7.5, 15.5, 2.35)).join(P.cyl(.4, .02, "light", 18).at(7.5, 15.5, 2.33)).join(P.tube([(7.5, 15.5, 2.45), (7.5, 15.5, r.h)], .03, STEEL, 6))
    lights(ship, f, r, 2, False, 1.2, 1.2)


def room_school(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    ins.join(P.box(4.4, .06, 1.4, "wood", .01, (8.0, r.y0+.05, 1.7))).join(P.box(4.1, .02, 1.15, pal("#26352E", .9), 0, (8.0, r.y0+.09, 1.7)))
    ins.join(sh.plate("lesson").turned("z", 180).at(7.6, r.y0+.105, 1.8))
    for i in range(3):
        for k in range(3):
            x, y = 6.0+i*1.9, -1.8+k*1.9
            f.at(P.box(1.0, .5, .04, "wood", .008, (0, 0, .6)).join(P.box(.05, .4, .58, YELLOW, 0, (-.42, 0, .3))).join(P.box(.05, .4, .58, YELLOW, 0, (.42, 0, .3))), x, y, 0, (1.0, .5, .62))
            f.at(W.stool((W.ORANGE, W.GREEN, W.BLUE)[(i+k) % 3]), x, y+.55, 0, (.32, .32, .46))
            ins.join(P.box(.24, .18, .02, pal((W.CREAM, W.RUST, W.TEAL)[(i*2+k) % 3], .9), 0, (x+.1, y, .63)))
    f.at(P.box(1.6, .7, .76, "wood", .02, (0, 0, .38)), 9.6, -4.2, 0, (1.6, .7, .8))
    f.wall(W.shelf(2.4, 1.6, .4, 23), "+y", 6.0, 2.4, .4, 1.6)
    f.wall(W.shelf(2.4, 1.6, .4, 25), "+y", 9.0, 2.4, .4, 1.6)
    ins.join(rug(3.4, 1.4, W.BLUE).at(7.5, 5.8, 0))
    for k in range(9):                                       # planets on strings
        rr = (.34, .12, .2, .09, .16, .1, .14, .22, .11)[k]
        z = r.h-.7-(k % 3)*.18
        ins.join(P.lathe([(0, -rr), (rr*.7, -rr*.7), (rr, 0), (rr*.7, rr*.7), (0, rr)], pal((W.OCHRE, W.CREAM, W.RUST, W.BLUE)[k % 4], .7), 12).at(5.2+k*.7, 1.6+math.sin(k)*1.2, z))
        ins.join(P.rod((5.2+k*.7, 1.6+math.sin(k)*1.2, z), (5.2+k*.7, 1.6+math.sin(k)*1.2, r.h), .004, BLACK, 4))
    lights(ship, f, r, 2, True, 1.2)


def room_shop(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    f.at(P.box(.7, 4.0, 1.0, pal(W.GREEN), .02, (0, 0, .5)).join(P.box(.8, 4.2, .05, "wood", .01, (0, 0, 1.02))), 8.4, -11.6, 0, (.8, 4.2, 1.05))
    ins.join(P.box(.4, .5, .35, BRASS, .04, (8.4, -10.4, 1.22))).join(P.cyl(.07, .16, pal(W.CREAM), 10).at(8.3, -12.6, 1.05))
    for k in range(3):
        f.wall(W.shelf(2.4, 2.4, .5, 50+k, 5), far, -19.6+k*2.6 if k < 2 else -10.4, 2.4, .5, 2.4)
        f.at(W.shelf(2.6, 1.7, .5, 60+k, 4), 6.6, -19.8+k*1.7, 0)
        ship.solid((6.6, -20.05+k*1.7, .85), (2.6, .5, 1.7), kind="furniture")
    f.wall(W.locker(1.5, 2.0, .5, pal(W.RUST), 3), "+y", 6.0, 1.5, .5, 2.0)
    for k in range(7):
        ins.join(P.box(.02, .5, .9, pal((W.ORANGE, W.BLUE, W.CREAM, W.GREEN)[k % 4], .95), .005, (4.9+k*.25, r.y1-1.2, 1.9)))
    ins.join(P.rod((4.7, r.y1-1.2, 2.4), (6.8, r.y1-1.2, 2.4), .02, STEEL, 6))
    ship.term("term_shop", (8.0, -11.6, 1.1), "trade", (-1, 0, 0))
    lights(ship, f, r, 2, True, 1.1)


def room_wash(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    f.wall(P.box(3.6, .5, .14, pal("#E4DDD2", .3), .03, (0, -.25, .85)).join(P.box(3.5, .02, .8, "bare", 0, (0, -.02, 1.6))), "-y", 7.2, 3.6, .5, .95)
    for k in range(4):
        x = 5.9+k*.88
        ins.join(P.cyl(.17, .02, DARK, 14).at(x, r.y0+.28, .915)).join(P.tube([(x, r.y0+.05, .9), (x, r.y0+.05, 1.1), (x, r.y0+.2, 1.1)], .014, BRASS, 6, .05))
    for k in range(4):                                       # stalls with unlike curtains
        x = 5.0+k*1.25
        ins.join(P.box(.06, 1.3, 2.0, pal(W.CREAM), .01, (x-.62, r.y1-.66, 1.0)))
        ship.solid((x-.62, r.y1-.66, 1.0), (.06, 1.3, 2.0))
        ins.join(P.cyl(.09, .04, BRASS, 12).at(x, r.y1-.5, 2.15)).join(P.tube([(x, r.y1-.03, 1.1), (x, r.y1-.03, 2.2), (x, r.y1-.5, 2.2)], .016, BRASS, 6, .08))
        ins.join(drape(.8, 1.95, (W.ORANGE, W.TEAL, W.CREAM, W.BLUE)[k], k).at(x-.18, r.y1-1.33, 0))
    ins.join(P.box(.06, 1.3, 2.0, pal(W.CREAM), .01, (9.38, r.y1-.66, 1.0)))
    f.at(long_seat(2.0), 7.4, -27.6, 0, (2.0, .36, .48))
    f.wall(P.box(.8, .7, .95, pal("#E4DDD2", .4), .04, (0, -.35, .475)).join(P.cyl(.24, .02, DARK, 16).turned("x", 90).at(0, -.7, .5)), far, -28.0, .8, .72, 1.0)
    f.term("wash", "-y", 7.2, .6)
    lights(ship, f, r, 2, False, .9, .8)


def room_stores(ship, sh, f, r):
    far, near = walls(r)
    for k in range(4):
        y = 26.9+k*2.4
        for q in range(2):
            f.at(W.shelf(2.5, 3.2, .6, 70+k*2+q, 6), -10.4+q*2.6, y, 0)
        ship.solid((-9.1, y-.3, 1.6), (5.2, .6, 3.2), kind="furniture")
    f.at(P.crate(W.BLUE), -5.4, 34.9, 5, (1.2, 1.2, 1.2))
    f.at(P.crate(W.ORANGE), -5.2, 33.2, -6, (1.2, 1.2, 1.2))
    ship.inside.join(P.ladder(3.0, .45, YELLOW).turned("x", 8).at(-7.4, 28.6, 0))
    f.wall(W.machine(1.4, .5, 1.6, pal(W.GREYP), 77), "-y", -9.6, 1.4, .52, 1.7)
    f.term("storage", "-y", -9.6, .7)
    lights(ship, f, r, 2, False, 1.4, 1.2)


def room_garden(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    for i, x in enumerate((-11.6, -8.6, -5.6)):
        for k in range(3):
            y = 5.6+k*6.4
            if i == 2 and k == 1:
                continue                                     # clear of the door
            L = 4.6
            f.at(P.box(1.3, L, .62, "wood", .02, (0, 0, .31)).join(P.box(1.16, L-.14, .02, pal("#3B2A1E", .97), 0, (0, 0, .63))), x, y, 0, (1.3, L, .64))
            for j in range(14):
                ins.join(W.plant(1.1+.5*((i+j+k) % 3), i*17+k*5+j).at(x-.32+.64*(j % 2), y-L/2+.35+(j//2)*.65, .44))
            if (i+k) % 2:                                    # beans up a frame
                ins.join(P.tube([(x, y-2, .6), (x, y-2, 2.4), (x, y+2, 2.4), (x, y+2, .6)], .025, YELLOW, 6))
                for j in range(8):
                    ins.join(W.plant(1.5, j+3).at(x, y-1.8+j*.5, 1.0+.35*(j % 3)))
    ins.join(W.pipes([(-10.1, r.y0+.2, 2.9), (-10.1, r.y1-.2, 2.9)], 2, .04, .1, 1, (1, 0, 0)))
    f.term("garden", "-y", -7.1, .4)
    ins.join(P.cyl(.3, .7, pal(W.BLUE, .5), 14).at(-7.1, r.y0+.45, 0))
    ship.solid((-7.1, r.y0+.45, .35), (.6, .6, .7), kind="furniture")
    lights(ship, f, r, 2, True, 1.0)


def room_bunks(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    cs = (W.ORANGE, W.GREEN, W.BLUE, W.RUST, W.TEAL, W.OCHRE)
    n = 0
    for x in (-10.6, -7.9, -5.2):
        for wall in ("+y", "-y"):
            y = r.y1-1.05 if wall == "+y" else r.y0+1.05
            for d in (-.46, .46):
                if d > 0 and x > -6:
                    continue
                f.at(W.bunk(cs[n % 6], 3), x+d, y, 0, (.84, 2.0, 2.8))
                n += 1
            ins.join(drape(1.4, 2.5, cs[(n+2) % 6], n).at(x-.1, y+(-1.12 if wall == "+y" else 1.12), 0)) if n % 4 < 2 else None
    ship.term("term_bunk", (-7.9, r.y1-2.2, .8), "bunk", (0, -1, 0))
    for k in range(4):
        f.at(W.locker(.6, 1.9, .5, pal(cs[k]), 1), -10.0+k*.62, -7.2, 0)
    ship.solid((-9.07, -7.45, .95), (2.5, .5, 1.9), kind="furniture")
    f.at(W.table(1.6, .8), -8.6, -4.4, 0, (1.6, .8, .8))
    for sg in (-1, 1):
        f.at(long_seat(1.5), -8.6, -4.4+sg*.7, 0, (1.5, .34, .48))
    ins.join(rug(3.0, 2.2, W.ORANGE).at(-6.6, -9.6, 0))
    lights(ship, f, r, 2, True, .9)


def room_suits(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    for k in range(7):                                       # suits on racks
        x = -9.7+k*.85
        c = pal((W.ORANGE, W.CREAM, W.GREEN, W.GREYP)[k % 4], .85)
        y = r.y1-.35
        ins.join(P.box(.46, .26, .72, c, .08, (x, y, 1.35))).join(P.lathe([(.12, 0), (.17, .1), (.16, .24), (.06, .33), (0, .34)], c, 14).at(x, y, 1.72))
        ins.join(P.box(.26, .04, .16, "glass", .02, (x, y-.16, 1.9)))
        for sg in (-1, 1):
            ins.join(P.rod((x+sg*.28, y, 1.62), (x+sg*.33, y-.04, 1.0), .075, c, 8)).join(P.rod((x+sg*.12, y, 1.0), (x+sg*.13, y, .2), .095, c, 8)).join(P.box(.16, .3, .14, DARK, .03, (x+sg*.13, y-.04, .1)))
        ins.join(P.box(.34, .16, .5, DARK, .03, (x, y+.2, 1.4)))
    ins.join(P.rod((-10.2, r.y1-.2, 2.2), (-4.3, r.y1-.2, 2.2), .03, STEEL, 6))
    ship.solid((-7.2, r.y1-.35, 1.0), (6.2, .7, 2.0), kind="furniture")
    ship.term("term_suits", (-7.2, r.y1-.9, 1.1), "suit_rack", (0, -1, 0))
    for k in range(3):
        f.wall(W.locker(1.8, 2.0, .5, pal((W.SLATE, W.OCHRE, W.SLATE)[k]), 3), "-y", -9.2+k*1.9, 1.8, .5, 2.0)
    f.at(long_seat(3.0), -7.4, -23.2, 0, (3.0, .36, .48))
    f.wall(W.machine(1.4, .6, 1.8, pal(W.TEAL), 88), far, -25.6, 1.4, .62, 1.9)
    for k in range(5):
        ins.join(P.cyl(.11, 1.0, pal((W.GREEN, W.CREAM)[k % 2], .4), 12, bevel=.03).at(-10.1, -21.4+k*.28, 0))
    lights(ship, f, r, 2, True, 1.0)
