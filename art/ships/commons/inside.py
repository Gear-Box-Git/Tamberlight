"""The Commons from inside: hold, gallery, the Street and its sheds, engine room, stair tower, bridge."""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, fittings as F, rot
from shipkit.print import printed, _sheet
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from stray.patchwork import P
from .plan import *
from .parts import reveal, rungs, wall_x, wall_y

OAK, SOIL, WHITE = pal("#83603A", .6), pal("#3B2A1E", .97), pal("#E4DDD2", .4)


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
    sh.far = False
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
        ins.join(reveal(r.side*r.depth, r.side*(r.depth+.3), c, z+h/2, w, h, OAK if r.roof != "glass" else pal(W.CREAM)))
        ins.join(P.ring(square(w+.18, h+.18), square(w, h), 0, .03, STEEL).moved(
            np.array([[0, 0, -r.side, r.side*r.depth], [-r.side, 0, 0, c], [0, 1, 0, z+h/2], [0, 0, 0, 1.0]])))
        ship.solid((r.side*(r.depth+.1), c, z+h/2), (.1, w, h))
    for c, w, z, h in fronts(r):                             # shop windows on the street
        d.cut(r.name, near, c-w/2, c+w/2, z, z+h)
        d.cut("street", "+x" if r.side > 0 else "-x", c-w/2, c+w/2, z, z+h)
        m = shop_window(w, h, OAK if r.style != "ostrell" else STEEL)
        ins.join(m.moved(np.array([[0, 0, 1, r.side*4.08], [1, 0, 0, c], [0, 1, 0, z+h/2], [0, 0, 0, 1.0]])))
        ship.solid((r.side*4.08, c, z+h/2), (.08, w, h))


square = lambda w, h: [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]


def shop_window(w, h, mat):
    """Glass with two bars in a frame as deep as the wall, on XY."""
    m = P.box(w-.02, h-.02, .012, "glassclear", 0)
    for s in (-1, 1):
        m.join(P.box(.07, h+.14, .25, mat, 0, (s*(w/2+.005), 0, 0))).join(P.box(w-.06, .07, .25, mat, 0, (0, s*(h/2+.005), 0)))
        m.join(P.box(.03, h-.06, .05, mat, 0, (s*w/6, 0, 0)))
    return m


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
            ring = P.ring([(x0-.1, p-.1), (x1+.1, p-.1), (x1+.1, q+.1), (x0-.1, q+.1)], [(x0, p), (x1, p), (x1, q), (x0, q)], c-.04, c+.32, YELLOW if k % 3 else OAK)
            ins.join(ring)
            for j in (1, 2, 3):
                ins.join(P.box(x1-x0, .06, .06, YELLOW if k % 3 else OAK, 0, ((x0+x1)/2, p+(q-p)*j/4, c)))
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
    sill = P.box(2*hw, .36, .06, OAK, .01, (0, y1+.17, z0-.03)).join(P.box(2*hw, .36, .06, DARK, .01, (0, y1+.17, z1+.03)))
    for sg in (-1, 1):
        for z, m in ((z0-.03, OAK), (z1+.03, DARK)):
            sill.join(P.box(.36, y1-y0-1.9, .06, m, .01, (sg*(hw+.17), (y0+y1)/2+.75, z)))
    ship.inside.join(sill)


# ---------------------------------------------------------------- pieces only this ship has
def fairy(q):
    """One bulb on a string of lights, its cap on the wire."""
    return W._spin([(.004, -.135), (.030, -.120), (.037, -.088), (.016, -.045)], "lightwarm", 8).join(W._disc(.017, .05, DARK, 6).at(z=-.05)).at(*q)


def seat(*a):
    """The shared seat, with plates that carry its back."""
    m = W.seat(*a)
    for s in (-1, 1):
        m.join(P.box(.014, .17, .21, STEEL, 0, (s*.247, -.245, .475)))
    return m


def galley(w, front):
    """W.galley() with the walls of its sink facing into the sink."""
    m = W.galley(w, front)
    for k, (i, mat, s, u) in enumerate(m.f):
        if mat == STEEL and len(i) == 4 and sorted(round(m.v[j][2], 4) for j in i) == [.74, .74, .8795, .8795]:
            m.f[k] = (i[::-1], mat, s, u)
    return m


def rug(w, d, c):
    return P.box(w, d, .02, pal(c, .97), 0, (0, 0, .012)).join(P.box(w-.3, d-.3, .01, pal(W.CREAM, .97), 0, (0, 0, .024))).join(P.box(w-.42, d-.42, .01, pal(c, .97), 0, (0, 0, .028)))


def cloth(m, v, faces, mat, smooth=False):
    """A sheet seen from both sides: the back lies 6 mm behind the front."""
    p = np.asarray(v, float)
    n = np.cross(p[faces[0][1]]-p[faces[0][0]], p[faces[0][2]]-p[faces[0][0]])
    m.add(p, faces, mat, smooth=smooth)
    return m.add(p-n/np.linalg.norm(n)*.006, [f[::-1] for f in faces], mat, smooth=smooth)


def long_seat(w=1.8):
    """Bench without a back: planks on two welded trestles."""
    m = W.boards(w, .36, .04, "x", int(w*10), .12).at(z=.435)
    for s in (-1, 1):
        x = s*(w/2-.22)
        m.join(P.tube([(x, -.16, .015), (x, -.12, .42), (x, .12, .42), (x, .16, .015)], .018, YELLOW, 8))
        for y in (-.16, .16):
            m.join(P.box(.07, .06, .012, DARK, 0, (x, y, .006)))
    return m.join(P.rod((.22-w/2, 0, .42), (w/2-.22, 0, .42), .014, YELLOW, 8))


size = _sheet.size


def hung(rows, w, h):
    """Notices from the Commons set over a board w by h, in rows from the top, on XZ facing -Y."""
    m = Mesh()
    for j, names in enumerate(rows):
        ws = [size("commons", n)[0] for n in names]
        gap = (w-sum(ws))/(len(ws)+1)
        x = -w/2
        for i, (n, e) in enumerate(zip(names, ws)):
            x += gap
            tall = size("commons", n)[1]
            z = h/2-h*(j+.5)/len(rows)+.03*math.sin(i*2.3+j)
            z = max(-h/2+tall/2+.02, min(h/2-tall/2-.02, z))
            m.join(printed("commons", n, hold=("one", "two", "two", "four")[(i+j) % 4], lean=1-2*(i % 2), pins=i+j, shadow=False).turned("y", 3*math.sin(i*1.7+j*2)).at(x+e/2, 0, z))
            x += e
    return m


def pinboard(w, h, felt, edge=OAK):
    """Empty notice board on XZ, its back at y = 0, facing -Y: felt in a wooden frame with a ledge for pins."""
    m = P.box(w, .02, h, pal(felt, .98), 0, (0, -.010, 0))
    for s in (-1, 1):
        m.join(P.box(w+.10, .036, .05, edge, .006, (0, -.018, s*(h/2+.025)))).join(P.box(.05, .034, h, edge, .006, (s*(w/2+.025), -.017, 0)))
        for k in (-1, 1):
            m.join(W.rivet(.008, .005, STEEL).turned("x", 90).at(s*(w/2+.025), -.036, k*(h/2+.025)))
    return m


def beam(L, mat=YELLOW, h=.40):
    """Rolled steel joist along Y, its top at z = 0."""
    m = P.box(.02, L, h-.05, mat, 0, (0, 0, -h/2))
    for z in (-.014, -h+.014):
        m.join(P.box(.26, L, .028, mat, 0, (0, 0, z)))
    return m


def trolley(drop, r=.25, w=.9):
    """Hoist hanging under a joist, its wheels on the lower flange. z = 0 is the underside of the joist."""
    m = W.winch(w, r, RED).turned("x", 180).at(0, 0, -.07).join(W.hook(drop).at(0, 0, -.07-r*1.6))
    for s in (-1, 1):
        m.join(P.box(.02, .5, .26, DARK, .006, (s*.16, 0, .02)))
        for y in (-.17, .17):
            m.join(P.cyl(.05, .05, STEEL, 14).turned("y", 90).at(s*.10-.025, y, .078))
        for y in (-.17, .17):
            m.join(P.rod((s*.17, y, .078), (s*.07, y, .078), .014, STEEL, 6))
    return m.join(P.box(w+.24, max(.5, r*2.2), .02, DARK, .004, (0, 0, -.07)))


def sprout(s, seed):
    """A plant without its pot, rooted at z = 0."""
    return W.plant(s, seed, False).at(0, 0, -.18*s)


def tub(r, h, c, seed):
    """Half a tank with a tree and flowers in it."""
    m = P.lathe([(r, 0), (r+.03, .03), (r, .06), (r, h-.05), (r+.045, h-.03), (r+.045, h), (r-.04, h), (r-.04, h-.06), (0, h-.05)], pal(c, .6), 40)
    m.join(P.lathe([(r-.03, h-.045), (0, h-.03)], SOIL, 24))
    for j in range(6):
        q = r*.58*(j > 0)
        m.join(sprout(2.6 if j == 0 else 1.7, seed+j).at(q*math.cos(j*1.26), q*math.sin(j*1.26), h-.05))
    return m


def floorboards(ins, x0, x1, y0, y1):
    rng = np.random.default_rng(3)
    n = round((x1-x0)/.22)
    for k in range(n):
        a, y = x0+(x1-x0)*k/n, y0
        while y < y1-.01:
            e = min(y1, y+rng.uniform(2.2, 4.6))
            e = y1 if y1-e < .8 else e
            ins.join(P.box((x1-x0)/n-.004, e-y-.004, .016, W.plank(rng), 0, (a+(x1-x0)/n/2, (y+e)/2, .006)))
            y = e


def frame(ship, x0, x1, y, z0, z1, mat=YELLOW, r=.09):
    """Welded portal frame against walls and ceiling, on bolted feet."""
    ship.inside.join(P.tube([(x0+r, y, z0), (x0+r, y, z1-r), (x1-r, y, z1-r), (x1-r, y, z0)], r, mat, 14, r*2.2))
    for x in (x0+r*1.5, x1-r*1.5):
        ship.inside.join(P.box(r*3, r*3.4, .016, DARK, .003, (x, y, z0+.008))).join(W.bolts([(x+(r*1.1 if x < (x0+x1)/2 else -r*1.1), y+s*r*1.3, z0+.016) for s in (-1, 1)], .016, .012))


def cot(c, seed=0):
    """Clinic bed on castors, along Y, head at +Y."""
    m = W.bedding(.80, 1.94, c, seed).at(z=.545)
    m.join(P.tube([(-.40, -.98, .52), (.40, -.98, .52), (.40, .98, .52), (-.40, .98, .52), (-.40, -.98, .52)], .022, STEEL, 8, .06)).join(P.box(.76, 1.92, .015, "darkmetal", 0, (0, 0, .535)))
    for y, h in ((1.0, 1.05), (-1.0, .82)):
        m.join(P.tube([(-.40, y, .12), (-.40, y, h), (.40, y, h), (.40, y, .12)], .018, WHITE, 8, .08))
        m.join(P.box(.76, .012, h-.62, WHITE, .003, (0, y, (h+.62)/2-.03)))
        for x in (-.40, .40):
            m.join(P.cyl(.055, .03, "rubber", 14, bevel=.006).turned("y", 90).at(x-.015, y, .055)).join(P.box(.05, .03, .06, STEEL, 0, (x, y, .11)))
    for s in (-1, 1):
        m.join(P.tube([(s*.43, .15, .52), (s*.43, .15, .84), (s*.43, .75, .84), (s*.43, .75, .52)], .011, STEEL, 7, .05))
    return m


def monitor():
    """Bedside monitor on a wall arm, back at y = 0, facing -Y."""
    m = P.box(.10, .02, .14, STEEL, .004, (0, -.01, 0)).join(P.rod((0, -.02, 0), (0, -.10, 0), .018, STEEL, 8)).join(P.box(.42, .08, .32, WHITE, .015, (0, -.14, 0)))
    m.join(P.box(.31, .004, .21, BLACK, 0, (-.03, -.182, .03)))
    for k, c in enumerate(("lightgreen", "lightamber")):
        z = .075-k*.09
        q = [(-.17, 0), (-.10, 0), (-.085, .035), (-.065, -.03), (-.05, 0), (.03, 0), (.045, .035), (.065, -.03), (.08, 0), (.11, 0)]
        m.join(P.tube([(a, -.186, z+b*(1-k*.5)) for a, b in q], .0025, c, 4))
    for k in range(3):
        m.join(W._face(W._knob(BLACK, .014)).at(.165, -.18, .09-k*.06))
    return m.join(P.tube([(.10, -.14, -.15), (.10, -.12, -.35), (.02, -.03, -.55)], .008, BLACK, 6, .08))


def bunk_curtain(c, seed, top):
    """Curtain pushed to one end of a rail that hangs from the ceiling at z = top."""
    m = W.curtain(-.80, -.25, 0, 2.62, .12, c, seed, (-.85, .85))
    for x in (-.83, .83):
        m.join(P.rod((x, 0, 2.61), (x, 0, top), .009, STEEL, 8)).join(P.cyl(.035, .008, STEEL, 12).at(x, 0, top-.008))
    return m


def suit(c, seed=0):
    """Pressure suit hanging from a hook 2.1 m up, facing -Y, y = 0 through its middle."""
    m = P.lathe([(.15, .86), (.205, .94), (.235, 1.38), (.22, 1.56), (.12, 1.65)], c, 18).moved(np.diag([1, .68, 1, 1.0]))
    m.join(P.lathe([(.08, 1.634), (.155, 1.63), (.15, 1.67), (.10, 1.672)], STEEL, 16))
    m.join(P.lathe([(.14, 1.66), (.165, 1.74), (.160, 1.86), (.10, 1.96), (0, 1.985)], pal(W.CREAM, .4), 20))
    v = [(.172*math.sin(t), -.172*math.cos(t), z) for z in (1.73, 1.85) for t in np.linspace(-1.0, 1.0, 7)]
    m.add(v, [(i, i+1, i+8, i+7) for i in range(6)], pal("#2A2018", .12, .4), smooth=True)
    m.join(P.tube([(p[0]*1.01, p[1]*1.01, p[2]) for p in v[:7]+v[13:6:-1]+v[:1]], .008, STEEL, 4))
    for s in (-1, 1):
        m.join(P.tube([(s*.19, 0, 1.52), (s*.29, -.01, 1.40), (s*.32, -.04, 1.16), (s*.31, -.09, .92)], .068, c, 12)).join(P.cyl(.074, .035, STEEL, 14).at(s*.31, -.085, .905))
        m.join(P.box(.085, .06, .15, DARK, .025, (s*.31, -.09, .84))).join(P.box(.03, .035, .09, DARK, .012, (s*.255, -.10, .86)))
        m.join(P.tube([(s*.10, 0, .95), (s*.115, 0, .60), (s*.12, 0, .12)], .090, c, 12)).join(P.cyl(.096, .03, STEEL, 14).at(s*.12, 0, .24))
        m.join(P.box(.15, .29, .10, DARK, .035, (s*.12, -.04, .085))).join(P.box(.155, .30, .03, "rubber", .008, (s*.12, -.04, .018)))
        m.join(P.tube([(s*.10, .17, 1.45), (s*.20, .04, 1.58), (s*.09, -.155, 1.42)], .014, BLACK, 6))
    m.join(P.box(.32, .15, .52, pal(W.GREYP, .6), .03, (0, .20, 1.32))).join(P.box(.19, .05, .13, DARK, .012, (0, -.165, 1.36)))
    for k in range(3):
        m.join(W._face(W._lamp(("lightgreen", "lightamber", RED)[k])).at(-.05+k*.05, -.19, 1.385))
    return m.join(P.tube([(0, .02, 1.98), (0, .02, 2.08), (0, .05, 2.12), (0, .08, 2.08)], .007, STEEL, 5))


def globe(r, c, ring=False):
    """Painted ball on a thread, its middle at z = 0."""
    m = P.lathe([(r*math.sin(t), -r*math.cos(t)) for t in np.linspace(0, math.pi, 9)], pal(c, .7), 20)
    if ring:
        m.join(P.rod((-r*1.5, 0, 0), (r*1.5, 0, 0), .004, STEEL, 5)).join(P.lathe([(r*1.35, -.004), (r*1.8, -.004), (r*1.8, .004), (r*1.35, .004), (r*1.35, -.004)], pal(W.CREAM), 24).turned("x", 18))
    return m


def garment(c, long=False):
    """Coat or shirt on a hanger, flat in XZ, its hook at the top (z = 0)."""
    h = .95 if long else .66
    o = [(-.21, -h), (.21, -h), (.20, -.34), (.28, -.60), (.37, -.55), (.24, -.17), (.09, -.10), (-.09, -.10), (-.24, -.17), (-.37, -.55), (-.28, -.60), (-.20, -.34)]
    m = P.slab(o, -.022, .022, pal(c, .97)).turned("x", 90)
    m.join(P.box(.012, .05, h-.2, pal(W.shade(c, -.3), .97), 0, (0, 0, -(h+.2)/2)))
    return m.join(P.tube([(0, 0, -.10), (0, 0, -.04), (.018, 0, -.018), (0, 0, .003), (-.018, 0, -.018)], .003, STEEL, 5))


def big_tank(r, L, c, bands=3):
    """Tank on its side along Y in cradles, bottom near z = 0.4, its gauge and outlet to starboard."""
    m = P.lathe([(0, 0), (r*.45, .05), (r*.80, .18), (r*.96, .40), (r, .62), (r, L-.62), (r*.96, L-.40), (r*.80, L-.18), (r*.45, L-.05), (0, L)], pal(c, .5), 36).turned("x", -90).at(0, -L/2, r+.4)
    for k in range(bands):
        y = -L/2+.8+(L-1.6)*k/(bands-1)
        m.join(P.lathe([(r-.012, -.06), (r+.025, -.06), (r+.025, .06), (r-.012, .06)], STEEL, 32).turned("x", 90).at(0, y, r+.4))
        arc = [(r*1.03*math.sin(t), r+.4-r*1.03*math.cos(t)) for t in np.linspace(-.95, .95, 13)]
        m.join(P.slab([(r*.95, 0), *[(a, b) for a, b in arc[::-1]], (-r*.95, 0)], -.07, .07, YELLOW).turned("x", 90).at(0, y, 0))
        m.join(P.box(r*2.1, .34, .03, DARK, .004, (0, y, .015)))
    for k in (.3, .7):                                       # weld seams between the bands
        m.join(P.lathe([(r-.003, -.014), (r+.007, 0), (r-.003, .014)], W.BEAD, 36).turned("x", 90).at(0, -L/2+L*k, r+.4))
    m.join(P.lathe([(.30, -.05), (.30, .05), (.36, .05), (.36, .08), (0, .08)], STEEL, 24).at(0, 0, 2*r+.4)).join(W.bolts([(.33*math.cos(t), .33*math.sin(t), 2*r+.48) for t in np.linspace(0, 6.283, 11)[:-1]], .016, .014))
    m.join(W._face(W.gauge(.12, 30)).turned("z", 90).at(r+.02, .5, r+.4)).join(P.box(.06, .5, .22, DARK, .01, (r+.005, .62, r+.4)))
    y = -L/2+1.6
    m.join(P.tube([(r*.8, y, .4+r*.42), (r+.18, y, .4+r*.42), (r+.18, y, 0)], .07, STEEL, 12, .12)).join(W.collar(.07).at(r+.18, y, 0))
    return m.join(W.valve(.13, RED, .08).turned("y", 90).at(r+.24, y, .55))


def furnace(r, h, top):
    """Smelting furnace facing +X: riveted shell, fire door on hinges, blower, thermocouples, flue to the ceiling at `top`."""
    m = P.lathe([(r*1.12, 0), (r*1.12, .26), (r*1.02, .30), (r, .34), (r, h-.8), (r*.93, h-.66), (.66, h-.05), (.62, h), (.62, top)], pal(W.RUST, .75, .2), 36)
    m.join(W.collar(.62, DARK).turned("x", 180).at(z=top))
    for z in (.9, 1.8, h-.9):
        m.join(P.lathe([(r-.002, -.06), (r+.03, -.06), (r+.03, .06), (r-.002, .06)], DARK, 48).at(z=z))
    x = r+.06
    m.join(P.box(.34, 1.16, .96, DARK, .02, (x-.14, 0, 1.02)))
    m.join(P.box(.04, .84, .62, STEEL, .01, (x+.05, 0, 1.02))).join(P.box(.03, .66, .44, DARK, .008, (x+.075, 0, 1.02)))
    for k in range(5):                                        # slots the fire shows through
        m.join(P.box(.008, .56, .030, "lightamber", 0, (x+.092, 0, .87+k*.075)))
    for z in (.82, 1.22):
        m.join(P.cyl(.028, .12, STEEL, 12).at(x+.06, -.47, z-.06)).join(P.box(.02, .30, .05, STEEL, .004, (x+.078, -.32, z)))
    m.join(P.tube([(x+.08, .36, .90), (x+.17, .36, .90), (x+.17, .36, 1.14), (x+.08, .36, 1.14)], .014, STEEL, 8, .03))
    m.join(W.motor(.16, .42).turned("z", 90).at(r*.55, -r*1.02, .42)).join(P.tube([(r*.55, -r*1.02, .58), (r*.55, -r*1.02, .74), (r*.45, -r*.70, .74)], .08, STEEL, 12, .1))
    for k, a in enumerate((38, 52)):
        c, q = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.join(W.gauge(.10, 20+k*50).moved(P.between((r*c, r*q, 1.45), (r*c*2, r*q*2, 1.45))))
        m.join(P.tube([((r-.02)*c, (r-.02)*q, 2.05), ((r+.10)*c, (r+.10)*q, 2.05), ((r+.10)*c, (r+.10)*q, 1.56), ((r+.01)*c, (r+.01)*q, 1.50)], .012, COPPER, 7, .04))
    return m


def anvil():
    """On a banded log."""
    m = P.lathe([(.30, 0), (.31, .03), (.29, .50), (.27, .52), (0, .52)], pal("#6E4F33", .85), 22)
    for z in (.10, .40):
        m.join(P.lathe([(.29, -.025), (.315, -.025), (.312, .025), (.29, .025)], DARK, 22).at(z=z))
    side = [(-.17, 0), (.17, 0), (.15, .05), (.07, .09), (.07, .17), (.20, .22), (.20, .30), (-.20, .30), (-.20, .22), (-.07, .17), (-.07, .09), (-.15, .05)]
    m.join(P.slab(side, -.065, .065, DARK).turned("x", 90).at(0, 0, .52))
    m.join(P.box(.40, .13, .012, "bare", .003, (0, 0, .826))).join(P.lathe([(.062, 0), (.050, .10), (.026, .20), (0, .235)], DARK, 14).turned("y", 90).at(.195, 0, .765))
    return m.join(P.box(.05, .05, .11, STEEL, .008, (-.10, 0, .857)).turned("z", 14)).join(P.rod((-.10, -.02, .86), (.12, .03, .846), .011, OAK, 8))


def crucible(up):
    """Pouring pot in a yoke, hung `up` metres from its rim to the ceiling."""
    m = P.lathe([(0, 0), (.34, 0), (.44, .05), (.52, .30), (.56, .86), (.60, .88), (.60, .93), (.52, .93), (.50, .78), (0, .78)], pal(W.SOOT, .7, .4), 32)
    m.join(P.lathe([(.505, .80), (0, .805)], "lightamber", 28)).join(P.lathe([(.53, -.04), (.555, -.04), (.565, .04), (.54, .04)], STEEL, 32).at(z=.55))
    for s in (-1, 1):
        m.join(P.cyl(.05, .16, STEEL, 14).turned("x", -90*s).at(0, s*.52, .55)).join(W.bolts([(0, 0, 0)], .03, .02).turned("x", -90*s).at(0, s*.68, .55))
    m.join(P.tube([(0, .64, .50), (0, .64, 1.42), (0, -.64, 1.42), (0, -.64, .50)], .035, STEEL, 12, .14))
    m.join(P.rod((0, 0, 1.42), (0, 0, .93+up), .016, STEEL, 8)).join(P.box(.3, .3, .02, DARK, .004, (0, 0, .92+up))).join(P.lathe([(0, 1.38), (.06, 1.40), (.06, 1.46), (.02, 1.52)], DARK, 14))
    return m


def washer():
    """Washing machine, back at y = 0, facing -Y."""
    m = P.box(.76, .66, .92, WHITE, .025, (0, -.36, .50))
    for x in (-.30, .30):
        for y in (-.62, -.10):
            m.join(P.cyl(.03, .045, "rubber", 10).at(x, y, 0))
    d = P.lathe([(.255, 0), (.255, .022), (.235, .034), (.205, .034), (.195, .016)], STEEL, 32).join(P.lathe([(.197, .018), (.12, .034), (0, .038)], pal("#1B2226", .1), 28))
    m.join(W._face(d).at(0, -.69, .44)).join(P.box(.03, .05, .10, DARK, .008, (.232, -.722, .44)))
    m.join(P.box(.72, .012, .13, pal(W.TEAL, .6), .003, (0, -.693, .86)))
    for k in range(3):
        m.join(W._face(W._knob(BLACK, .024)).at(-.26+k*.09, -.70, .86))
    return m.join(W._face(W._lamp("lightgreen")).at(.18, -.70, .86)).join(P.box(.13, .01, .05, BLACK, .002, (.27, -.70, .86))).join(P.tube([(.2, -.02, .7), (.2, .0, 1.0)], .014, BLACK, 8))


def basins(w, n):
    """Long steel trough with n taps and a mirror, back at y = 0, facing -Y."""
    prof = [(0, .92), (-.02, .92), (-.05, .76), (-.42, .74), (-.47, .88), (-.50, .88), (-.50, .85), (-.485, .85), (-.44, .71), (-.03, .73), (0, .80)]
    m = P.slab(prof, -w/2, w/2, "bare").moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    for s in (-1, 1):
        m.join(P.box(.02, .50, .22, "bare", 0, (s*(w/2+.005), -.25, .81)))
        m.join(P.slab([(0, .42), (0, .72), (-.40, .71)], -.02, .02, STEEL).moved(np.array([[0, 0, 1, s*(w/2-.4)], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
    m.join(P.box(w+.06, .02, .74, OAK, .006, (0, -.010, 1.62))).join(P.box(w-.04, .006, .64, "bare", 0, (0, -.023, 1.62)))
    m.join(P.box(w, .11, .02, OAK, .004, (0, -.065, 1.19)))
    for k in range(n):
        x = -w/2+w*(k+.5)/n
        m.join(P.cyl(.024, .03, BRASS, 12).turned("x", 90).at(x, 0, 1.05)).join(P.tube([(x, 0, 1.05), (x, -.17, 1.05), (x, -.17, .99)], .013, BRASS, 8, .035))
        for s, c in ((-1, RED), (1, pal(W.BLUE))):
            m.join(P.cyl(.012, .05, BRASS, 8).turned("x", 90).at(x+s*.09, 0, 1.05)).join(P.box(.055, .012, .014, c, .003, (x+s*.09, -.056, 1.05)))
        m.join(P.cyl(.028, .004, DARK, 12).at(x, -.24, .7485)).join(P.tube([(x, -.24, .73), (x, -.24, .46), (x, -.12, .46), (x, 0, .56)], .019, STEEL, 8, .05))
        m.join(W.mug((W.CREAM, W.ORANGE, W.BLUE, W.GREEN)[k % 4]).at(x+.24, -.065, 1.20))
    return m


def counter(w, d, c):
    """Serving counter: plank front on a kick board, steel top."""
    m = W.boards(w-.02, .86, .03, "y", int(w*7), .22, None).turned("x", 90).at(0, -d/2+.03, .52)
    for s in (-1, 1):
        m.join(P.box(.04, d-.04, .86, pal(c, .6), .004, (s*(w/2-.02), 0, .52)))
    m.join(P.box(w-.06, .02, .86, pal(c, .6), 0, (0, d/2-.02, .52))).join(P.box(w-.08, d-.12, .10, DARK, 0, (0, 0, .05)))
    m.join(P.box(w+.16, d+.15, .045, "bare", .008, (0, 0, .972)))
    return m.join(P.rod((-w/2, -d/2-.05, .22), (w/2, -d/2-.05, .22), .018, BRASS, 10)).join(P.cyl(.026, .012, BRASS, 10).turned("y", 90).at(w/2-.004, -d/2-.05, .22)).join(P.cyl(.026, .012, BRASS, 10).turned("y", 90).at(-w/2-.008, -d/2-.05, .22)).join(P.box(w, .05, .012, BRASS, 0, (0, -d/2-.025, .20)))


def stall_wall():
    """Shower partition reaching 1.31 m from the wall at y = 0, on two feet."""
    m = P.box(.04, 1.31, 1.88, pal(W.CREAM), .006, (0, -.655, 1.07)).join(P.box(.055, .04, 2.0, STEEL, .004, (0, -1.29, 1.0)))
    for y in (-.05, -1.29):
        m.join(P.box(.05, .04, .14, STEEL, 0, (0, y, .07))).join(P.cyl(.035, .01, STEEL, 12).at(0, y, 0))
    return m


def garden_bed(w, L, n, seed):
    """Raised bed of planks nailed to posts, along Y."""
    m = P.box(w-.10, L-.10, .03, SOIL, 0, (0, 0, .555))
    rng = np.random.default_rng(seed)
    for z in (.10, .30, .50):
        for s in (-1, 1):
            c = [W.plank(rng) for _ in range(2)]
            m.join(P.box(.04, L, .192, c[0], .006, (s*(w/2-.02), 0, z))).join(P.box(w-.084, .04, .192, c[1], .006, (0, s*(L/2-.02), z)))
    for a in (-1, 1):
        for y in (-L/2+.09, 0, L/2-.09):
            m.join(P.box(.07, .08, .66, OAK, .006, (a*(w/2-.076), y, .33)))
    for j in range(n):
        m.join(sprout(1.1+.5*((j+seed) % 3), seed*5+j).at(-.32+.64*(j % 2), -L/2+.35+(j//2)*(L-.7)/max(1, n//2-1), .57))
    return m


def beans(L, seed):
    """Frame over a bed with strings that beans climb."""
    m = P.tube([(0, -L/2, .5), (0, -L/2, 2.4), (0, L/2, 2.4), (0, L/2, .5)], .022, YELLOW, 8, .12)
    for j in range(6):
        y = -L/2+L*(j+.5)/6
        top = 1.7+.25*((j*3+seed) % 4)
        m.join(P.rod((0, y, .56), (0, y, 2.39), .004, pal(W.CREAM), 4))
        for i in range(int((top-.6)/.40)):
            m.join(sprout(.62, j*3+i+seed).turned("z", i*70).at(0, y, .62+i*.40))
    return m


def school_desk(c):
    """Seen from -Y of the pupil: planks on a pipe frame with a shelf and a book."""
    m = W.boards(1.0, .5, .028, "x", len(c), .17).at(z=.592)
    for s in (-1, 1):
        m.join(P.tube([(s*.42, -.20, .012), (s*.42, -.20, .58), (s*.42, .20, .58), (s*.42, .20, .012)], .015, YELLOW, 8, .05))
    m.join(P.rod((-.42, -.20, .2), (.42, -.20, .2), .012, YELLOW, 8)).join(P.box(.82, .34, .014, "darkmetal", 0, (0, -.02, .47)))
    return m.join(P.box(.24, .17, .020, pal(W.CREAM, .95), 0, (.1, 0, .632))).join(P.box(.25, .18, .006, pal(c, .8), .002, (.1, 0, .645)))


def register():
    """Old brass till, facing -Y."""
    m = P.slab([(-.20, 0), (.20, 0), (.20, .34), (.08, .36), (-.06, .20), (-.20, .16)], -.24, .24, BRASS).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    m.join(P.box(.50, .42, .02, OAK, .004, (0, 0, .010))).join(P.box(.42, .012, .085, DARK, .003, (0, -.203, .075))).join(P.box(.06, .02, .012, BRASS, .003, (0, -.214, .075)))
    for i in range(3):
        for j in range(6):
            m.join(P.cyl(.013, .020, pal(W.CREAM, .4), 8).at(-.15+j*.06, -.17+i*.05, .170+i*.0143))
    m.join(P.box(.34, .06, .11, DARK, .01, (0, .14, .395))).join(P.box(.28, .004, .06, pal(W.CREAM, .3), 0, (0, .108, .398)))
    return m.join(P.tube([(.24, .04, .16), (.30, .04, .16), (.30, .04, .30)], .010, STEEL, 8, .02)).join(P.cyl(.018, .05, OAK, 10).at(.30, .04, .29))


def hold(ship, sh, f):
    ins, z = ship.inside, HOLD_Z
    for k in range(8):
        y = 21.5+k*6.2
        frame(ship, -8, 8, y, z, HOLD_TOP, YELLOW if k % 3 else pal(W.RUST), .16)
        if k % 2 == 0:
            for sg in (-1, 1):
                ins.join(P.rod((sg*7.8, y, z+5.4), (sg*5.4, y, HOLD_TOP-.2), .09, YELLOW, 12))
    for sg in (-1, 1):                                       # the hold is lined with other ships
        for k in range(9):
            y0, y1 = 20+(BOW-.16-20)*k/9, 20+(BOW-.16-20)*(k+1)/9
            nm = ("grey", "green", "mixed", "orange", "cream", "slate", "yellow", "bone", "mixed")[(k*2+(sg > 0)*3) % 9]
            ins.join(wall_x(sh, nm, sg*7.985, -sg, y0, y1, z, z+3.9 if k % 3 else HOLD_TOP-.3))
    a, b, x0, z0, z1 = BOW-.16, BOW, RAMP_W/2, z, z+RAMP_H      # edges of the ramp's opening, as thick as the bow
    for p, q in (((-x0, z0), (x0, z0)), ((x0, z0), (x0, z1)), ((x0, z1), (-x0, z1)), ((-x0, z1), (-x0, z0))):
        ins.add([(p[0], a, p[1]), (q[0], a, q[1]), (q[0], b, q[1]), (p[0], b, p[1])], [(0, 1, 2, 3)], "deck" if p[1] == q[1] == z0 else YELLOW)
    # stair to the Street
    W.stair(ship, (STAIR[2], STAIR[1], z), (STAIR[2], STAIR[0], 0), 1.4)
    well(ship)
    for k in range(3):                                       # legs under the stair
        y = 41-k*4.6
        h = 12.2*(STAIR[1]-y)/(STAIR[1]-STAIR[0])
        for sg in (-1, 1):
            ins.join(P.rod((STAIR[2]+sg*.6, y, z), (STAIR[2]+sg*.6, y, z+h-.03), .06, YELLOW, 12)).join(P.box(.24, .24, .014, DARK, .003, (STAIR[2]+sg*.6, y, z+.007)))
        ins.join(P.box(1.36, .12, .10, YELLOW, .006, (STAIR[2], y, z+h-.09)))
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
                    ins.join(W.crate(cols[n % 5]).at(*p))
                    hh = 1.2
                    if n % 2:
                        ins.join(W.crate(cols[(n+2) % 5]).turned("z", 4).at(p[0], p[1], z+1.15))
                        hh = 2.4
                    ship.solid((p[0], p[1], z+hh/2), (1.2, 1.2, hh), kind="furniture")
                else:
                    ship.crate_slot(p)
    f.wall(W.shelf(3.2, 2.6, .8, 3, 4), "-y", -3.5, 3.2, .8, 2.6)
    f.wall(W.bench(2.2, 5), "-y", 5.6, 2.2, .7, 1.0)
    for k in range(5):
        f.at(W.drum((W.ORANGE, W.BLUE, W.RUST, W.GREYP, W.GREEN)[k]), 7.3-(k % 2)*.7, 22.4+k*.65, 0, (.6, .6, .9))
    f.wall(W.machine(1.6, .7, 2.0, pal(W.OCHRE), 4, "power"), "+x", 30.8, 1.6, .7, 2.1)
    f.term("scanner", "+x", 30.8, .9)
    ins.join(sh.plate("scanner").turned("z", -90).at(7.97, 30.8, z+2.7))
    ins.join(W.pipes([(7.5, f.y[0]+.005, -5.0), (7.5, f.y[1]-.005, -5.0)], 4, .09, .28, 1, (0, 0, -1)))
    ins.join(W.pipes([(-7.5, f.y[0]+.005, -5.0), (-7.5, f.y[1]-.005, -5.0)], 3, .11, .3, 3, (0, 0, -1)))
    ins.join(sh.plate("ask").at(0, BOW-.175, z+6.6))
    f.at(P.box(.10, .10, 1.25, YELLOW, .008, (0, .05, .625)).join(P.box(.34, .34, .014, DARK, .003, (0, .03, .007))).join(W.switchbox(.26, .36, .10).at(0, 0, 1.08)), 5.0, 64.2, 0, (.3, .3, 1.3))
    ship.term("term_ramp", (4.7, 63.8, z+1.0), "door_ramp", (0, -1, 0))
    ins.join(beam(40).at(2.4, 43, HOLD_TOP-.32)).join(trolley(1.4, .28, 1.1).at(2.4, 52, HOLD_TOP-.72))   # overhead hoist, bolted under the frames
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
    ins.join(W.pipes([(-2.7, f.y[0]+.005, z+3.7), (-2.7, f.y[1]-.005, z+3.7)], 4, .08, .24, 2, (1, 0, 0)))
    for y, use, c, w, h, kind in ((-9.7, "tanks", W.OCHRE, 2.6, 2.4, "tanks"), (-3.5, "cooler", W.TEAL, 3.4, 2.9, "cooler"), (8.9, "shield", W.SLATE, 3.4, 3.0, "coil"), (15.1, "air_plant", W.CREAM, 3.0, 2.6, "air")):
        f.wall(W.machine(w, 1.3, h, pal(c), int(y)+20, kind), "+x", y, w, 1.35, h)
        f.term(use, "+x", y, 1.55)
        ins.join(sh.plate(use).turned("z", -90).at(5.47, y, z+h+.75))
        for s in (-1, 1):                                    # bolted to the pipes behind it
            ins.join(P.box(.07, .34, .05, STEEL, .003, (5.515, y+s*.70, z+h+.75)))
        for s in (-1, 1):
            ins.join(W.pipes([(5.6, y+s*.70, z+h-.01), (5.6, y+s*.70, f.z[1]-.005)], 2, .08, .22, int(y+9) % 6, (0, s, 0)))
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
        ins.join(P.box(.092, 3.1, .74, DARK, .01, (s*3.940, r.door, r.dh+.62 if r.dh < 2.5 else 3.36)))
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
            ins.join(P.rod((s*3.1, q-w/2-.25, z+h+.21), (s*3.1, q+w/2+.25, z+h+.21), .015, STEEL, 8))
            for e in (q-w/2-.22, q+w/2+.22):                 # arms that hold it up
                ins.join(P.rod((s*3.12, e, z+h+.20), (s*3.97, e, z+h+.12), .011, STEEL, 8)).join(P.box(.012, .06, .10, STEEL, .002, (s*3.978, e, z+h+.12)))
        solid_y = [q for q, *_ in fronts(r)]
        for k, q in enumerate(solid_y):                      # something under each window
            x = s*3.62
            if r.side < 0 and WELL[2]-1.2 < q < WELL[3]+1.2:
                continue
            if (k+int(r.y0)) % 2:
                ins.join(long_seat(1.7).turned("z", 90).at(x, q, 0))
                ship.solid((x, q, .24), (.38, 1.7, .48), kind="furniture")
            else:
                ins.join(P.box(.42, 1.6, .40, pal(r.awning, .8), .02, (x, q, .24))).join(P.box(.36, 1.54, .02, SOIL, 0, (x, q, .435)))
                for e in (-.6, .6):
                    ins.join(P.box(.36, .08, .05, DARK, 0, (x, q+e, .025)))
                for j in range(4):
                    ins.join(sprout(1.25, j+int(q) % 4).at(x, q-.6+j*.4, .44))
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
    y = a+.4
    while y < b-1.4:                                         # deck plates replaced one at a time, none on top of another
        l = rng.uniform(1.0, 2.2)
        x = -3.5
        while x < 2.9:
            w = min(rng.uniform(.9, 2.0), 3.5-x)
            if rng.random() < .36 and not (x < WELL[1]+.3 and WELL[2]-l < y < WELL[3]+.4):
                ins.join(P.box(w-.02, l-.02, .010, ("plate", "grate", pal(W.SLATE, .6, .3), pal(W.RUST, .75, .2), pal("#8A8478", .7), "plate")[rng.integers(6)], 0, (x+w/2, y+l/2, .004)))
                if rng.random() < .25:
                    ins.join(W.bolts([(x+w/2+i*(w/2-.07), y+l/2+j*(l/2-.07), .009) for i in (-1, 1) for j in (-1, 1)], .014, .004))
            x += w
        y += l
    ins.join(P.box(.07, b-a-1, .014, pal(W.CREAM, .8), 0, (1.55, (a+b)/2, .008)))
    # the gaps between sheds: lockers, taps, a noticeboard, bottles
    for y, s, m, w, h in ((8.5, 1, W.locker(.9, 2.0, .4, pal(W.RUST), 2), .9, 2.0), (-6.9, 1, W.shelf(.9, 2.0, .35, 6), .9, 2.0), (20.8, 1, W.machine(1.0, .4, 1.9, pal(W.TEAL), 2), 1.0, 1.9),
                          (1.5, -1, W.locker(.9, 2.0, .4, pal(W.BLUE), 2), .9, 2.0)):
        ins.join(m, chain(T(s*3.95, y, 0), rot("z", -90*s)))
        ship.solid((s*3.75, y, h/2), (.4, w, h), kind="furniture")
    board = pinboard(4.4, 1.4, "#6F6A4E")
    board.join(hung((("council", "goat", "quilt", "barber", "union", "lessons", "swap_boots", "dance", "lost_hen", "stove_rota"),
                     ("band", "bed_free", "poem", "baby", "trade_seed", "safety_fire", "found_teeth", "noise")), 4.3, 1.36).at(0, -.0205, 0))
    ins.join(board.turned("z", -90).at(3.985, -38.5, 1.75))
    ship.term("term_board", (3.7, -38.5, 1.5), "job_board", (-1, 0, 0))
    # welded portals, one crooked yellow family from end to end
    busy = [r.door for r in SHEDS]+[q for r in SHEDS for q, *_ in fronts(r)]+[-39.9, -38.5, -37.1, 8.5, -6.9, 20.8, 1.5]+[STAIR[0]+k for k in range(1, 10)]
    for k in range(12):
        y = a+.1+(b-a-.2)*k/11
        y = min(np.arange(y-4, y+4, .1), key=lambda t: abs(t-y)+50*max(0, 1.75-min(abs(t-q) for q in busy)))
        y = min(max(y, a+.1), b-.1)
        frame(ship, -4, 4, y, 0, c, YELLOW if k % 3 else pal(W.RUST, .6, .2), .13)
    # tables down the middle, a tree in a cut-down tank, bikes and carts
    for k, y in enumerate((-41, -30, -18, 18, 48)):
        x = .2 if k % 2 else -.3
        ins.join(tub(.95, .5, (W.ORANGE, W.CREAM, W.TEAL)[k % 3], k*3).at(x, y, 0))
        ship.solid((x, y, .4), (1.7, 1.7, .8), kind="furniture")
    for k, y in enumerate((-35.5, -24, -2, 7.5, 40.5)):
        x = (-1, 1)[k % 2]*.7
        ins.join(W.table(1.6, .8).at(x, y, 0))
        ship.solid((x, y, .4), (1.6, .8, .8), kind="furniture")
        for j, (dx, dy) in enumerate(((-.5, -.75), (.5, -.75), (-.5, .75), (.5, .75))):
            ins.join(W.stool((W.ORANGE, W.GREEN, W.BLUE, W.CREAM)[(k+j) % 4]).at(x+dx, y+dy, 0))
            ship.solid((x+dx, y+dy, .23), (.32, .32, .46), kind="furniture")
        for j in range(2):
            ins.join(W.mug((W.ORANGE, W.CREAM, W.BLUE)[j]).turned("z", j*70).at(x-.4+j*.35, y+.1*(j-1), .760))
    ins.join(rug(3.0, 4.2, W.RUST).at(0, 7.5, 0))
    # strings of bulbs and bunting, pipes under the eaves
    for k in range(12):
        y = a+3+(b-a-6)*k/11
        p = [(-3.985+7.97*j/12, y+math.sin(k)*1.2*j/12, c-.55-.75*math.sin(math.pi*j/12)) for j in range(13)]
        ins.join(P.tube(p, .012, BLACK, 4))
        for j, q in enumerate(p[1:-1]):
            if k % 2:
                ins.join(fairy(q))
            else:
                col = pal((W.ORANGE, W.GREEN, W.CREAM, W.BLUE)[j % 4], .95)
                v = [(q[0]-.16, q[1], q[2]), (q[0]+.16, q[1], q[2]), (q[0], q[1], q[2]-.36)]
                cloth(ins, v, [(0, 1, 2)], col)
        ship.lamp(f"light_street_{k+1}", (0, y, 3.7), "#FFC98A", 2.0, 11)
    for s in (-1, 1):
        ins.join(W.pipes([(s*3.72, a+.3, 4.75), (s*3.72, b-.3, 4.75)], 3, .07, .2, 1+s, (0, 0, -1), wall=(s*.28, 0, 0), every=6))
    # signs across the way
    for y, n in ((30.0, "way_fore"), (-13.0, "way_aft")):
        for t in (0, 180):
            nm = n if t == 0 else {"way_fore": "way_aft", "way_aft": "way_fore"}[n]
            ins.join(sh.plate(nm).turned("z", t).at(1.2, y-.03 if t == 0 else y+.03, 3.55))
        ins.join(P.box(3.3, .05, .56, DARK, .01, (1.2, y, 3.55)))
        for x in (-.2, 2.6):
            ins.join(P.rod((x, y, 3.8), (x, y, c), .012, STEEL, 8)).join(P.cyl(.05, .012, STEEL, 12).at(x, y, c-.012))
    ins.join(sh.plate("name", 6.4, .76).at(0, b-.014, 4.35))
    ins.join(sh.plate("engine").turned("z", 180).at(0, a+.014, 3.1))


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
        for k in range(3):                                   # side by side off the tank, one above another to the wall
            y, h = -59-.34*k, 4.6+.34*k
            ins.join(W.pipes([(sg*6.4, y, 2.3), (sg*6.4, y, h), (sg*3.5, y, h), (sg*3.5, y0+.005, h)], 1, .12, seed=sg+1+k))
    f.wall(W.machine(3.4, 1.0, 2.8, pal(W.SLATE), 11, "drive"), "+x", -54.0, 3.4, 1.05, 2.8)
    f.term("long_drive", "+x", -54.0, 1.25)
    f.wall(W.machine(3.4, 1.0, 2.6, pal(W.OCHRE), 12, "pump"), "-x", -54.0, 3.4, 1.05, 2.6)
    f.term("engines", "-x", -54.0, 1.25)
    ins.join(sh.plate("drive").turned("z", -90).at(x1-.014, -54.0, 3.4)).join(sh.plate("engines").turned("z", 90).at(x0+.014, -54.0, 3.4))
    f.at(seat(YELLOW, pal(W.GREEN, .9), "canvas"), 4.6, -48.4, 0, (.56, .56, .6))
    ship.seat("seat_engineer", (4.6, -48.4, .52), (4.6, -48.3, 1.24), "engineer")
    f.at(W.console(2.0, pal(W.TEAL), seed=6), 4.6, -47.6, 0, (2.0, .5, .8))
    for k in range(2):
        W.screen(ship, f"engine_{k+1}", 4.2+k*.8, -47.35, .98, 20, 8-16*k, .42)
    f.wall(W.bench(2.4, 7), "+y", -4.4, 2.4, .7, 1.0)
    f.wall(W.shelf(1.6, 2.4, .5, 12, 4), "-x", -49.6, 1.6, .5, 2.4)
    f.term("power", "+y", 2.0, .4)
    g = P.box(.90, .18, 1.2, pal(W.OCHRE), .015, (0, -.09, 0)).join(W._face(W.controls(.80, 1.08, 61)).at(0, -.181, 0))
    for k in range(3):                                       # conduits up to the ceiling
        g.join(P.rod((-.2+k*.2, -.09, .58), (-.2+k*.2, -.09, f.z[1]-1.5), .022, (STEEL, BLACK, pal(W.ORANGE))[k], 8))
    ins.join(g.at(2.0, y1, 1.5))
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
    for k, (px, z) in enumerate(((.9, 1.55), (-1.9, 1.55), (1.8, 4.97), (.4, 5.80), (-1.0, 6.65))):   # frames for posters, at eye level all the way up
        ins.join(pinboard(1.0, .7, ("#6F6A4E", "#5C6B66", "#7A5140", "#5C7078", "#6F6A4E")[k], (OAK, YELLOW, STEEL, pal(W.TEAL), OAK)[k]).at(px, y1, z))
        ins.join(printed("commons", ("p_union", "p_soup", "p_strike", "p_garden", "p_lamp")[k], hold="flat", scale=.985, shadow=False).at(px, y1-.0205, z))
    ins.join(W.plant(2.0, 2).at(3.6, y1-.4, 3)).join(W.plant(2.2, 5).at(-3.6, y1-.4, 6)).join(W.plant(1.8, 7).at(-3.5, y1-.5, 0))
    ins.join(sh.plate("bridge").at(-.4, y1-.014, 2.6)).join(sh.plate("bridge").at(1.2, y1-.014, 10.6))
    ins.join(W.pipes([(-3.8, y0+1.7, .1), (-3.8, y0+1.7, h-.1)], 3, .07, .2, 0, (0, 1, 0), wall=(-.2, 0, 0), every=3))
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
        f.at(seat(STEEL, pal(c, .9), "canvas"), x, 69.6, 0, (.56, .56, .6))
        ship.seat("seat_"+role, (x, 69.6, z+.52), (x, 69.7, z+1.24), {"gunner": "gunner", "scanner": "scanner"}[role])
        f.at(W.console(1.8, pal(c), seed=8+sg), x, 70.4, 0, (1.8, .5, .8))
        for k in range(2):
            W.screen(ship, f"{role}_{k+1}", x-.42+k*.84, 70.62, z+.95, 24, 10-20*k, .36)
    ship.term("term_crane", (-3.4, 70.2, z+.9), "crane", (0, -1, 0))
    f.at(W.table(2.4, 1.3), -1.2, 66.2, 0, (2.4, 1.3, .8))   # chart table
    ins.join(P.box(2.0, 1.0, .010, pal("#5C6B66", .8), .003, (-1.2, 66.2, z+.765)))
    for sg in (-1, 1):                                       # brass rule and parallel bar on the chart glass
        ins.join(P.box(1.9, .03, .008, BRASS, .002, (-1.2, 66.2+sg*.42, z+.774)))
    for n, x, y, t in (("fix_list", -1.75, 66.16, 7), ("water_days", -1.25, 66.22, -12)):
        ins.join(printed("commons", n, hold="lying", curl=.004, shadow=False).turned("x", -90).turned("z", t).at(x, y, z+.7708))
    ins.join(P.box(.6, .045, .010, OAK, .002).turned("z", 24).at(-.80, 66.05, z+.7752)).join(W.mug(W.ORANGE).at(-.3, 66.5, z+.771))
    ins.join(rug(3.4, 2.4, W.RUST).at(-1.2, 66.2, z))
    f.wall(W.locker(1.2, 1.95, .45, pal(W.GREEN), 2), "-y", -4.2, 1.2, .46, 1.95)
    f.wall(W.shelf(1.6, 1.9, .4, 21), "-y", -2.5, 1.6, .4, 1.9)
    f.wall(galley(1.2, pal(W.BLUE)), "-y", -.6, 1.2, .56, 1.0)
    f.term("locker", "-y", -4.2, .7)
    f.wall(W.extinguisher(), "-y", 1.6, up=.4, off=0)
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
    f.wall(W.shelf(3.0, 2.8, .6, 5, 4), "-y", 7.0, 3.0, .6, 2.8)
    f.wall(W.shelf(3.0, 2.8, .6, 15, 4), "-y", 10.4, 3.0, .6, 2.8)
    for k in range(4):
        f.wall(W.machine(1.4, .8, 1.0, pal((W.TEAL, W.ORANGE, W.SLATE, W.GREEN)[k]), k+30), far, 41.4+k*3.6, 1.4, .82, 1.0)
    # an engine bell on a stand, half rebuilt
    bell = W.nozzle(1.25, 1.9, .34, COPPER, 36).at(z=.80)
    bell.join(P.lathe([(.44, 0), (.62, .10), (.66, .30), (.66, .62), (.70, .62), (.70, .70), (.55, .78), (.30, .84), (0, .86)], STEEL, 32).at(z=2.62))
    bell.join(W.bolts([(.68*math.cos(t), .68*math.sin(t), 3.32) for t in np.linspace(0, 6.283, 13)[:-1]], .02, .018))
    for k in range(3):                                       # feed pipes, one still open to the ring main
        c, q = math.cos(k*2.1+.4), math.sin(k*2.1+.4)
        bell.join(P.tube([(.3*c, .3*q, 3.42), (.3*c, .3*q, 3.62), (.86*c, .86*q, 3.62), (.86*c, .86*q, 2.75), (.62*c, .62*q, 2.75)], .045, (COPPER, STEEL, pal(W.ORANGE))[k], 10, .1)).join(W.collar(.045).at(.3*c, .3*q, 3.41))
    bell.join(W.motor(.14, .36).turned("z", 40).at(.62, -.46, 3.05))
    bell.join(P.lathe([(1.24, .70), (1.38, .70), (1.38, .82), (1.24, .82), (1.24, .70)], YELLOW, 48))
    for a in range(4):
        c, q = math.cos(a*1.571+.78), math.sin(a*1.571+.78)
        bell.join(P.rod((1.52*c, 1.52*q, .02), (1.33*c, 1.33*q, .74), .05, YELLOW, 12)).join(P.box(.24, .24, .02, DARK, .004, (1.52*c, 1.52*q, .01)))
        d, e = math.cos(a*1.571+2.35), math.sin(a*1.571+2.35)
        bell.join(P.rod((1.50*c, 1.50*q, .14), (1.50*d, 1.50*e, .14), .03, YELLOW, 10))
    ins.join(bell.at(9.2, 47.0, 0))
    ship.solid((9.2, 47, 1.7), (2.4, 2.4, 3.4), kind="furniture")
    ins.join(beam(r.y1-r.y0-.1).at(9.2, 47, r.h-.12)).join(trolley(1.0).at(9.2, 50.4, r.h-.52))
    for y in np.linspace(r.y0+.8, r.y1-.8, 5):
        ins.join(P.box(.34, .14, .13, DARK, .004, (9.2, y, r.h-.06)))
    for k in range(4):
        f.at(W.drum((W.ORANGE, W.BLUE, W.RUST, W.GREEN)[k]), 5.0+(k % 2)*.65, 53.9-(k//2)*.65, 0, (.6, .6, .9))
    f.at(W.crate(W.ORANGE), 6.2, 41.6, 8, (1.2, 1.2, 1.2))
    f.term("repair_bench", "+y", 7.0, .9)
    f.term("craft", "+y", 10.4, .9)
    lights(ship, f, r, 2, False, 1.8, 1.4)


def room_foundry(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    ins.join(P.box(.56, r.y1-r.y0, .72, "plate", 0, (-4.16-.28, (r.y0+r.y1)/2, 5.64)))      # boxed in: the Street's eaves come through here
    # two furnaces under the chimneys
    for x, y, h in ((-9.2, 42.5, 3.4), (-11.4, 51.6, 2.8)):
        R = 1.25
        ins.join(furnace(R, h, r.h).at(x, y, 0))
        ship.solid((x, y, 1.5), (2.4, 2.4, 3.0), kind="furniture")
        ship.lamp(f"light_furnace_{int(y)}", (x+R+.8, y, 1.1), "#FF9A4A", 2.2, 7)
    f.term("refine", far, 42.5, 5.9, 1.2)
    # crucible on a hoist, moulds, ingots, anvil
    ins.join(crucible(r.h-1.93).at(-7.6, 47.2, 1.0))
    ship.solid((-7.6, 47.2, 1.4), (1.1, 1.1, .9), kind="furniture")
    for k in range(2):                                       # moulds: one fresh from the pot
        g = P.box(.44, .92, .04, pal(W.SOOT, .9), .006, (0, 0, .11)).join(P.box(.28, .76, .02, "lightamber" if k == 0 else "bare", 0, (0, 0, .235)))
        for sg in (-1, 1):
            g.join(P.box(.10, 1.0, .22, pal(W.SOOT, .9), .02, (sg*.20, 0, .17))).join(P.box(.30, .10, .216, pal(W.SOOT, .9), .02, (0, sg*.45, .17))).join(P.box(.5, .10, .06, YELLOW, .006, (0, sg*.3, .03)))
            g.join(P.tube([(sg*.24, -.12, .20), (sg*.31, -.12, .20), (sg*.31, .12, .20), (sg*.24, .12, .20)], .012, STEEL, 8, .03))
        f.at(g, -10.0+k*.8, 47.4-k*.2, 0, (.5, 1.0, .34))
    for k in range(18):
        ins.join(P.slab([(-.12, 0), (.12, 0), (.09, .13), (-.09, .13)], -.35, .35, (COPPER, STEEL, BRASS)[k % 3]).turned("x", 90).at(-12.6+(k % 3)*.3, 45.4+(k//9)*.9, .046+.131*(k % 9//3)))
    for y in (45.15, 45.65, 46.05, 46.55):                   # bearers under the ingots
        ins.join(P.box(.95, .08, .05, OAK, .004, (-12.3, y, .025)))
    ship.solid((-12.3, 45.8, .3), (.9, 1.7, .6), kind="furniture")
    f.wall(W.shelf(2.4, 2.6, .6, 19, 4), "-y", -11.6, 2.4, .6, 2.6)
    f.at(W.crate(W.RUST), -5.4, 41.5, 12, (1.2, 1.2, 1.2))
    for k in range(4):
        f.at(W.drum((W.SOOT, W.RUST, W.OCHRE, W.SLATE)[k]), -9.4+(k % 2)*.65, 53.9-(k//2)*.65, 0, (.6, .6, .9))
    f.at(anvil(), -6.6, 51.8, 20, (.6, .6, .8))
    f.wall(W.bench(2.4, 14, "bare"), "+y", -6.6, 2.4, .7, 1.0)
    f.wall(W.shelf(2.8, 2.6, .6, 17, 4), "-y", -6.6, 2.8, .6, 2.6)
    lights(ship, f, r, 2, True, 1.5)


def room_mess(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    f.wall(galley(3.4, pal(W.ORANGE)), "+y", 6.4, 3.4, .56, 1.0)
    f.wall(galley(2.6, pal(W.TEAL)), "+y", 9.6, 2.6, .56, 1.0)
    f.at(counter(4.6, .6, W.ORANGE), 7.6, 33.6, 0, (4.8, .75, 1.0))
    for k in range(5):
        ins.join(W.pot(.17, .20, (STEEL, COPPER, pal(W.RUST))[k % 3]).turned("z", k*35).at(5.8+k*.8, 33.6, .995))
    for i in range(2):
        for k in range(2):
            x, y = 6.6+i*3.6, 25.4+k*3.6
            f.at(W.table(2.6, .85), x, y, 0, (2.6, .85, .8))
            for sg in (-1, 1):
                f.at(long_seat(2.4), x, y+sg*.80, 0, (2.4, .36, .48))
            for j in range(5):
                ins.join((P.lathe([(.05, 0), (.105, .016), (.10, .020), (.055, .007), (0, .007)], pal((W.CREAM, W.ORANGE, W.BLUE)[j % 3], .4), 18) if j % 2 else W.mug((W.CREAM, W.ORANGE, W.BLUE)[j % 3])).at(x-1+j*.48, y+(.2 if j % 2 else -.15), .760))
            ins.join(W.plant(.7, i+k).at(x+.1, y, .760))
    ins.join(sh.plate("menu").at(8.0, r.y1-.36, 2.75))
    for x in (7.0, 9.0):
        ins.join(P.box(.03, .35, .03, STEEL, 0, (x, r.y1-.175, 2.75)))
    f.term("food", "+y", 6.4, .8)
    lights(ship, f, r, 2, True, 1.2)


def room_clinic(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    for k in range(3):
        x = 5.4+k*2.1
        f.at(cot((W.TEAL, W.ORANGE, W.BLUE)[k], k), x, r.y1-1.1, 0, (.9, 2.1, .8))
        ins.join(W.curtain(-.95, .95, 0, r.h-.32, .25, W.TEAL if k % 2 else W.CREAM, k).turned("z", 90).at(x+1.05, r.y1-1.1, 0))
        for y in (-1.95, -.25):                              # the rail hangs from the ceiling
            ins.join(P.rod((x+1.05, r.y1+y, r.h-.32), (x+1.05, r.y1+y, r.h), .009, STEEL, 8)).join(P.cyl(.035, .008, STEEL, 12).at(x+1.05, r.y1+y, r.h-.008))
        ins.join(monitor().at(x, r.y1, 1.65))
        ship.term(f"term_bed_{k+1}", (x, r.y1-1.9, .8), "medical_bed", (0, -1, 0))
    f.wall(galley(2.8, pal(W.CREAM)), "-y", 7.4, 2.8, .56, 1.0)
    f.wall(W.locker(1.4, 2.0, .45, pal("#E4DDD2"), 2), "-y", 5.0, 1.4, .46, 2.0)
    f.wall(W.machine(1.4, .6, 1.7, pal(W.CREAM), 41), far, 12.6, 1.4, .62, 1.8)
    f.at(W.stool(W.TEAL), 8.8, 14.6, 0, (.4, .4, .5))
    x, y = 7.5, r.y1-2.9                                     # lamp on a jointed arm over the middle bed's foot
    lamp = P.lathe([(0, .165), (.10, .16), (.34, .10), (.44, .02), (.44, 0), (.41, 0), (.33, .05), (0, .06)], WHITE, 32).flipped().join(P.lathe([(.40, .004), (0, .004)], WHITE, 28).flipped())
    for k in range(7):
        q = .25*(k > 0)
        lamp.join(P.cyl(.075, .012, "light", 16).at(q*math.cos(k*1.047), q*math.sin(k*1.047), -.006))
    ins.join(lamp.at(x, y, 2.15)).join(P.tube([(x, y, 2.28), (x, y, 2.50), (x+.5, y-.25, 2.58), (x+.5, y-.25, r.h)], .022, STEEL, 10, .06)).join(W.collar(.022).turned("x", 180).at(x+.5, y-.25, r.h))
    lights(ship, f, r, 2, False, 1.2, 1.2)


def room_school(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    ins.join(pinboard(4.2, 1.2, "#26352E").turned("z", 180).at(8.0, r.y0, 1.7)).join(P.box(4.3, .09, .02, OAK, .004, (8.0, r.y0+.045, 1.045)))
    for k in range(4):                                       # chalks on the ledge
        ins.join(P.cyl(.006, .07, pal((W.CREAM, W.ORANGE, W.CREAM, W.TEAL)[k], .95), 8).turned("y", 90).turned("z", 20*k).at(7.0+k*.13, r.y0+.06, 1.061))
    ins.join(sh.plate("lesson").turned("z", 180).at(7.6, r.y0+.05, 1.8))
    for i in range(3):
        for k in range(3):
            x, y = 6.0+i*1.9, -1.8+k*1.9
            f.at(school_desk((W.CREAM, W.RUST, W.TEAL)[(i*2+k) % 3]), x, y, 0, (1.0, .5, .62))
            f.at(W.stool((W.ORANGE, W.GREEN, W.BLUE)[(i+k) % 3]), x, y+.55, 0, (.32, .32, .46))
    desk = W.boards(1.6, .7, .035, "x", 8, .17).at(z=.725)
    for sg in (-1, 1):
        desk.join(P.box(.42, .60, .66, pal(W.GREEN, .6), .006, (sg*.54, 0, .395))).join(P.box(.40, .56, .06, DARK, 0, (sg*.54, 0, .03)))
        for k in range(3):
            desk.join(F.drawer(.40, .20, pal(W.GREEN, .6), STEEL).at(sg*.54, -.30, .175+k*.215))
    f.at(desk.join(P.box(.70, .02, .40, pal(W.GREEN, .6), 0, (0, .28, .52))).join(W.mug(W.RUST).at(.5, .1, .760)), 9.6, -4.2, 180, (1.6, .7, .8))
    f.wall(W.shelf(2.4, 1.6, .4, 23), "+y", 6.0, 2.4, .4, 1.6)
    f.wall(W.shelf(2.4, 1.6, .4, 25), "+y", 9.0, 2.4, .4, 1.6)
    ins.join(rug(3.4, 1.4, W.BLUE).at(7.5, 5.8, 0))
    for k in range(9):                                       # planets on strings
        rr = (.34, .12, .2, .09, .16, .1, .14, .22, .11)[k]
        z = r.h-.7-(k % 3)*.18
        ins.join(globe(rr, (W.OCHRE, W.CREAM, W.RUST, W.BLUE)[k % 4], k == 7).at(5.2+k*.7, 1.6+math.sin(k)*1.2, z))
        ins.join(P.rod((5.2+k*.7, 1.6+math.sin(k)*1.2, z), (5.2+k*.7, 1.6+math.sin(k)*1.2, r.h), .004, BLACK, 4))
    lights(ship, f, r, 2, True, 1.2)


def room_shop(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    floorboards(ins, f.x[0], f.x[1], r.y0, r.y1)
    f.at(counter(4.0, .62, W.GREEN).turned("z", -90), 8.4, -11.6, 0, (.8, 4.2, 1.05))
    ins.join(register().turned("z", 90).at(8.42, -10.4, .995)).join(W.mug(W.CREAM).at(8.3, -12.6, .995))
    pan = P.lathe([(.02, .16), (.10, .17), (.13, .20), (.125, .202), (.09, .176), (0, .172)], BRASS, 20)   # scales
    ins.join(P.box(.22, .30, .10, pal(W.RUST), .02, (8.4, -11.6, 1.045))).join(pan.join(P.cyl(.014, .08, STEEL, 10).at(z=.09)).at(8.4, -11.6, .995)).join(W.gauge(.07, 20).turned("y", 90).at(8.51, -11.6, 1.05))
    for k in range(3):
        f.wall(W.shelf(2.4, 2.4, .5, 50+k, 4), far, -19.6+k*2.6 if k < 2 else -10.4, 2.4, .5, 2.4)
        f.at(W.shelf(2.6, 1.7, .5, 60+k, 3), 6.6, -19.8+k*1.7, 0)
        ship.solid((6.6, -20.05+k*1.7, .85), (2.6, .5, 1.7), kind="furniture")
    f.wall(W.locker(1.5, 2.0, .5, pal(W.RUST), 3), "+y", 6.0, 1.5, .5, 2.0)
    for k in range(7):
        ins.join(garment((W.ORANGE, W.BLUE, W.CREAM, W.GREEN)[k % 4], k % 3 == 1).turned("z", 90+(k*37 % 17)-8).at(4.95+k*.26, r.y1-1.2, 2.10))
    ins.join(P.rod((4.7, r.y1-1.2, 2.10), (6.8, r.y1-1.2, 2.10), .014, STEEL, 10))
    for x in (4.72, 6.78):
        ins.join(P.rod((x, r.y1-1.2, 2.09), (x, r.y1-1.2, r.h), .012, STEEL, 8)).join(P.cyl(.05, .012, STEEL, 12).at(x, r.y1-1.2, r.h-.012))
    ship.term("term_shop", (8.0, -11.6, 1.1), "trade", (-1, 0, 0))
    lights(ship, f, r, 2, True, 1.1)


def room_wash(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    f.wall(basins(3.6, 4), "-y", 7.2, 3.6, .5, .95, off=0)
    for k in range(4):                                       # stalls with unlike curtains
        x = 5.0+k*1.25
        ins.join(stall_wall().at(x-.62, r.y1, 0))
        ship.solid((x-.62, r.y1-.66, 1.0), (.06, 1.3, 2.0))
        ins.join(P.lathe([(.02, .10), (.03, .05), (.085, .02), (.085, 0), (0, 0)], BRASS, 20).flipped().at(x, r.y1-.5, 2.09))
        ins.join(P.tube([(x, r.y1-.03, 1.1), (x, r.y1-.03, 2.24), (x, r.y1-.5, 2.24), (x, r.y1-.5, 2.17)], .014, BRASS, 8, .08)).join(P.box(.22, .05, .09, STEEL, .01, (x, r.y1-.025, 1.1)))
        for e, c in ((-.07, RED), (.07, pal(W.BLUE))):
            ins.join(W._face(W._knob(c, .022)).at(x+e, r.y1-.05, 1.1))
        ins.join(P.box(1.12, 1.24, .05, "bare", .01, (x+.005, r.y1-.63, .025))).join(P.cyl(.045, .004, DARK, 14).at(x, r.y1-.5, .050))
        ins.join(W.curtain(x-.54, x+.12+.1*(k % 2), r.y1-1.27, 1.93, .10, (W.ORANGE, W.TEAL, W.CREAM, W.BLUE)[k], k, (x-.59, x+.60)))
    ins.join(stall_wall().at(9.38, r.y1, 0))
    ship.solid((9.38, r.y1-.66, 1.0), (.06, 1.3, 2.0))
    f.at(long_seat(2.0), 7.4, -27.6, 0, (2.0, .36, .48))
    f.wall(washer(), far, -28.0, .8, .72, 1.0)
    f.term("wash", "-y", 7.2, .6)
    lights(ship, f, r, 2, False, .9, .8)


def room_stores(ship, sh, f, r):
    far, near = walls(r)
    for k in range(3):
        y = 26.9+k*3.2
        for q in range(2):
            f.at(W.shelf(2.5, 3.2, .6, 70+k*2+q, 5), -10.4+q*2.6, y, 0)
        ship.solid((-9.1, y-.3, 1.6), (5.2, .6, 3.2), kind="furniture")
    f.at(W.crate(W.BLUE), -5.4, 34.9, 5, (1.2, 1.2, 1.2))
    f.at(W.crate(W.ORANGE), -5.2, 33.2, -6, (1.2, 1.2, 1.2))
    ship.inside.join(rungs(3.1, .45, YELLOW, False).turned("x", -8).at(-7.4, 29.02, .01))
    f.wall(W.machine(1.4, .5, 1.6, pal(W.GREYP), 77), "-y", -9.6, 1.4, .52, 1.7)
    f.term("storage", "-y", -9.6, .7)
    lights(ship, f, r, 2, False, 1.4, 1.2)


def room_garden(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    q = [(-4.12, r.y0-.3, r.h-.02), (-4.12, r.y1+.3, r.h-.02), (-4.12, r.y1+.3, r.h+.36), (-4.12, r.y0-.3, r.h+.36)]
    ins.add(q, [(3, 2, 1, 0)], pal(W.CREAM))                 # closes the eaves, which the glass roof leaves in sight
    c = [(-r.depth+.4, r.y0+.4), (-4.6, r.y0+.4), (-4.6, r.y1-.4), (-r.depth+.4, r.y1-.4)]
    for a, b in zip(c, c[1:]+c[:1]):                         # upstand round the open ceiling, up to the glass
        ins.join(P.box(abs(b[0]-a[0])+.03, abs(b[1]-a[1])+.03, .36, pal(W.CREAM), 0, ((a[0]+b[0])/2, (a[1]+b[1])/2, r.h+.18)))
    (x0, y0), (x1, y1) = c[0], c[2]
    for xa, xb, ya, yb in ((-r.depth-.28, -4.17, r.y0-.28, y0), (-r.depth-.28, -4.17, y1, r.y1+.28), (-r.depth-.28, x0, y0, y1), (x1, -4.17, y0, y1)):
        ins.add([(xa, ya, r.h+.31), (xb, ya, r.h+.31), (xb, yb, r.h+.31), (xa, yb, r.h+.31)], [(0, 1, 2, 3)], pal(W.CREAM))      # seen from the deck through the glass
    for i, x in enumerate((-11.6, -8.6, -5.6)):
        for k in range(3):
            y = 5.6+k*6.4
            if i == 2 and k == 1:
                continue                                     # clear of the door
            L = 4.6
            f.at(garden_bed(1.3, L, 10, i*3+k), x, y, 0, (1.3, L, .64))
            if (i+k) % 2:
                ins.join(beans(L-.5, i+k).at(x, y, 0))
    ins.join(W.pipes([(-10.1, r.y0+.2, 2.9), (-10.1, r.y1-.2, 2.9)], 2, .04, .1, 1, (1, 0, 0), wall=(0, 0, r.h-2.9), every=4))
    for x in (-11.6, -8.6, -5.6):                            # sprinkler over each row
        ins.join(P.tube([(-10.05, 12.0, 2.9), (x, 12.0, 2.9), (x, 12.0, 2.62)], .016, COPPER, 8, .05)).join(P.lathe([(.016, .05), (.05, .02), (.05, 0), (0, 0)], BRASS, 14).flipped().at(x, 12.0, 2.58))
    f.term("garden", "-y", -7.1, .4)
    ins.join(P.lathe([(.27, 0), (.30, .03), (.30, .64), (.32, .66), (.32, .70), (.28, .70), (.28, .60), (0, .60)], pal(W.BLUE, .5), 28).at(-7.1, r.y0+.45, 0)).join(P.lathe([(.28, .61), (0, .61)], pal("#2E4A52", .08), 24).at(-7.1, r.y0+.45, 0))
    ins.join(P.tube([(-7.1, r.y0, 1.1), (-7.1, r.y0+.36, 1.1), (-7.1, r.y0+.36, .88)], .018, COPPER, 8, .05)).join(W.collar(.018).turned("x", -90).at(-7.1, r.y0, 1.1)).join(W.valve(.06, RED, .04).at(-7.1, r.y0+.18, 1.118))
    ship.solid((-7.1, r.y0+.45, .35), (.6, .6, .7), kind="furniture")
    lights(ship, f, r, 2, True, 1.0)


def room_bunks(ship, sh, f, r):
    ins = ship.inside
    far, near = walls(r)
    cs = (W.ORANGE, W.GREEN, W.BLUE, W.RUST, W.TEAL, W.OCHRE)
    n = 0
    for wall in ("+y", "-y"):                                # each open towards the gap beside it, a full metre
        y = r.y1-1.05 if wall == "+y" else r.y0+1.05
        for x, turn in ((-11.12, 0), (-9.10, 0), (-7.08, 0), (-4.66, 180)):
            f.at(W.bunk(cs[n % 6], 3), x, y, turn, (.84, 2.0, 2.8))
            n += 1
        ins.join(bunk_curtain(cs[(n+2) % 6], n, r.h).at(-8.1, y+(-1.16 if wall == "+y" else 1.16), 0))
    ship.term("term_bunk", (-7.9, r.y1-2.2, .8), "bunk", (0, -1, 0))
    for k, y in enumerate((-9.41, -8.79, -6.21, -5.59)):     # between the windows
        f.wall(W.locker(.6, 1.9, .5, pal(cs[k]), 1), far, y, .62, .5, 1.9)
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
        ins.join(suit(pal((W.ORANGE, W.CREAM, W.GREEN, W.GREYP)[k % 4], .85), k).at(x, r.y1-.42, .02))
    ins.join(P.rod((-10.2, r.y1-.36, 2.125), (-4.3, r.y1-.36, 2.125), .018, STEEL, 12))
    for x in (-10.1, -7.6, -5.0, -4.4):
        ins.join(P.box(.04, .40, .04, STEEL, 0, (x, r.y1-.20, 2.125))).join(P.box(.10, .012, .16, STEEL, .002, (x, r.y1-.006, 2.125)))
    ship.solid((-7.2, r.y1-.35, 1.0), (6.2, .7, 2.0), kind="furniture")
    ship.term("term_suits", (-7.2, r.y1-.9, 1.1), "suit_rack", (0, -1, 0))
    for k in range(3):
        f.wall(W.locker(1.8, 2.0, .5, pal((W.SLATE, W.OCHRE, W.SLATE)[k]), 3), "-y", -9.2+k*1.9, 1.8, .5, 2.0)
    f.at(long_seat(3.0), -7.4, -23.2, 0, (3.0, .36, .48))
    f.wall(W.machine(1.4, .6, 1.8, pal(W.TEAL), 88), far, -25.6, 1.4, .62, 1.9)
    for k in range(5):
        ins.join(W.flask(.11, 1.0, (W.GREEN, W.CREAM)[k % 2]).at(-10.2, -21.4+k*.28, 0))
    lights(ship, f, r, 2, True, 1.0)
