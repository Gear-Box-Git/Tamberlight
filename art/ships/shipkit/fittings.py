"""Things people touch, made for arm's length: soft pads, seats, grab handles, ladders, door handles, door buttons,
pipe ends, clamps and drawers. All return a Mesh around the origin unless the comment says otherwise."""
import math
import numpy as np
from .mesh import Mesh, T, rot, chain, fine, detail
from . import prims as P
from .mats import pal, STEEL, DARK, BLACK, YELLOW, WHITE, GREY


def pad(sx, sy, sz, mat, r=.04, crown=0.0, sag=0.0, k=2, mid=3):
    """Soft box centred on the origin: round edges, smooth shading, top swollen by `crown`, middle pressed in by `sag`."""
    if not fine():
        return P.box(sx, sy, sz, mat)
    h = np.array([sx, sy, sz])/2
    r = min(r, *(h*.98))
    arcs = r*np.tan(np.radians(np.linspace(0, 45, k+1)))
    lines = []
    for a in h:
        c = np.linspace(-(a-r), a-r, mid) if a-r > .01 else np.array([-(a-r), a-r])
        lines.append(np.r_[-(a-r)-arcs[:0:-1], c, a-r+arcs[1:]])
    m, seen = Mesh(), {}
    def vert(p):
        core = np.clip(p, -(h-r), h-r)
        d = p-core
        q = core+d/np.linalg.norm(d)*r
        if q[2] > 0:
            q[2] += (crown*(1-(q[0]/h[0])**2)*(1-(q[1]/h[1])**2)-sag*math.exp(-6*((q[0]/h[0])**2+(q[1]/h[1])**2)))*q[2]/h[2]
        key = tuple(np.round(q, 5))
        if key not in seen:
            seen[key] = len(m.v)
            m.v.append(tuple(map(float, q)))
        return seen[key]
    for ax in range(3):
        u, w = (ax+1) % 3, (ax+2) % 3
        for s in (-1, 1):
            g = []
            for a in lines[u]:
                row = []
                for b in lines[w]:
                    p = np.zeros(3)
                    p[ax], p[u], p[w] = s*h[ax], a, b
                    row.append(vert(p))
                g.append(row)
            for i in range(len(g)-1):
                for j in range(len(g[0])-1):
                    f = [g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1]][::s]
                    f = [a for n, a in enumerate(f) if a != f[n-1]]
                    if len(f) > 2:
                        m.f.append((tuple(f), mat, True, None))
    return m


def flange(r, mat=STEEL, bolts=3, thick=.006):
    """Round foot plate on z = 0 for a bar of radius r, with its screws."""
    m = P.cyl(r*2.1, thick, mat, 20, bevel=thick*.3)
    if fine():
        for a in np.linspace(0, 2*math.pi, bolts, endpoint=False):
            m.join(P.cyl(r*.32, .003, DARK, 6).at(r*1.55*math.cos(a), r*1.55*math.sin(a), thick))
    return m


def handle(length=.25, mat=YELLOW, r=.014, stand=.05):
    """Grab handle along X with a bolted foot at each end, standing out along +Z from z = 0."""
    h = length/2
    m = P.tube([(-h, 0, 0), (-h, 0, stand), (h, 0, stand), (h, 0, 0)], r, mat, 10, min(.03, stand*.7))
    if fine() and length > .16:
        for x in (-h, h):
            m.join(flange(r, mat).at(x, 0, 0))
    return m


def door_handle(mat=STEEL):
    """Lever handle on its plate, on z = 0, lever along X."""
    m = P.box(.055, .17, .008, mat, .003, (0, 0, .004)).join(P.cyl(.016, .045, mat, 16).at(0, .03, .008))
    m.join(P.tube([(0, .03, .046), (.03, .03, .052), (.13, .03, .052)], .009, mat, 10, .02))
    m.join(P.cyl(.011, .004, BLACK, 14).at(0, -.04, .008))
    if fine():
        for y in (-.07, .07):
            m.join(P.cyl(.005, .003, DARK, 6).at(0, y, .008))
    return m


def ladder(height, width=.42, mat=P.RED, every=.3, back=None):
    """Ladder standing on the origin, rungs along X, climbed from the -Y side. back: gap to the wall behind (+Y) for its brackets."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.rod((s*width/2, 0, .006), (s*width/2, 0, height), .02, mat, 10))
        if fine():
            m.join(flange(.02, mat).at(s*width/2, 0, 0)).join(P.cyl(.021, .012, BLACK, 14, bevel=.004).at(s*width/2, 0, height-.002))
            for z in np.arange(.45, height-.1, 1.0) if back else ():
                m.join(P.box(.03, back, .03, mat, .004, (s*width/2, back/2, z))).join(P.box(.06, .006, .09, mat, .002, (s*width/2, back-.003, z)))
    for k in range(int(height/every)):
        z = every*(k+.7)
        m.join(P.rod((-width/2, 0, z), (width/2, 0, z), .015, mat, 10))
        if fine():
            m.join(P.rod((-width*.36, 0, z), (width*.36, 0, z), .0175, BLACK, 10))              # grip sleeve
    return m


def seat(frame=STEEL, cushion="cloth", trim="leather", arms=True):
    """Pilot or crew seat facing +Y, feet on z = 0, hip point near (0, 0, 0.52)."""
    if detail():
        m = P.box(.5, .5, .12, cushion, 0, (0, .02, .46)).join(P.box(.48, .12, .72, cushion).turned("x", 10).at(0, -.27, .86))
        return m.join(P.box(.34, .11, .2, trim).turned("x", 8).at(0, -.36, 1.36)).join(P.box(.3, .4, .4, "darkmetal", 0, (0, 0, .2)))
    m = pad(.36, .47, .10, cushion, .035, .012, .015, 3, 5).at(0, .03, .47)                          # seat, bolsters and shell
    for s in (-1, 1):
        m.join(pad(.10, .47, .13, trim, .04).turned("y", s*-12).at(s*.215, .03, .485))
    m.join(P.box(.50, .50, .035, frame, .012, (0, .02, .405)))
    b = chain(T(0, -.235, .54), rot("x", 10))                                                  # the back leans on this line
    m.join(P.box(.50, .03, .80, frame, .012, (0, -.075, .38)), b)
    m.join(pad(.34, .10, .36, cushion, .04).at(0, 0, .19), b).join(pad(.34, .10, .33, cushion, .04).at(0, -.004, .545), b)
    for s in (-1, 1):
        m.join(pad(.10, .13, .70, trim, .045).turned("z", s*18).at(s*.205, .01, .37), b)
    m.join(pad(.30, .10, .19, trim, .042, k=4).at(0, .005, .87), b)
    for x in (-.075, .075):
        m.join(P.rod((x, -.055, .70), (x, -.03, .87), .009, STEEL, 10), b)
    for s in (-1, 1):                                                                          # harness: straps lie on the cushions
        m.join(P.box(.045, .004, .60, "canvas", 0, (s*.085, .056, .40)), b)
        m.join(P.box(.055, .010, .035, STEEL, .003, (s*.085, .060, .46)), b)
        m.join(P.box(.045, .22, .004, "canvas", 0).turned("z", s*32).at(s*.105, .02, .5295))
        if arms:
            m.join(P.tube([(s*.265, -.16, .41), (s*.315, -.16, .46), (s*.315, -.14, .655)], .013, frame, 10, .04))
            m.join(pad(.065, .33, .045, trim, .02).at(s*.315, .0, .675))
        m.join(P.box(.05, .56, .022, "darkmetal", .004, (s*.17, 0, .011)))                      # floor rail, carriage and legs
        m.join(P.box(.036, .44, .02, STEEL, .003, (s*.17, 0, .031)))
        m.join(P.rod((s*.17, .17, .05), (s*.17, -.15, .39), .015, "darkmetal", 10)).join(P.rod((s*.145, -.17, .05), (s*.145, .15, .39), .015, "darkmetal", 10))
        m.join(P.cyl(.026, .06, STEEL, 14).turned("y", 90).at(s*.157-.03, 0, .22))
        for y in (-.25, .25):
            m.join(P.cyl(.009, .006, STEEL, 6).at(s*.17, y, .022))
    m.join(P.cyl(.034, .018, STEEL, 20, bevel=.004).at(0, .085, .53)).join(P.cyl(.020, .006, P.RED, 16).at(0, .085, .548))
    return m.join(P.tube([(.10, .28, .37), (.10, .33, .35), (-.10, .33, .35), (-.10, .28, .37)], .008, STEEL, 8, .03))   # slide bar


def door_button(ship, door, at, faces=(1, 0, 0), mat=YELLOW, bracket=.22):
    """Lit box that works a door from the ground, its back plate reaching `bracket` metres behind and above to the hull.
    Hang it 1.3 to 1.6 m above the ground, within 2 m of where people wait. faces: the way it looks, level."""
    x, y, z = at
    g = P.box(.26, .11, .42, mat, .014, (0, .055, 0)).join(P.box(.22, .012, .38, DARK, .006, (0, -.002, 0)))
    if bracket:
        g.join(P.box(.16, bracket, .05, STEEL, .008, (0, .10+bracket/2-.05, .19))).join(P.box(.16, .05, .20, STEEL, .008, (0, .125, .10)))
    g.join(P.cyl(.058, .022, STEEL, 24, bevel=.004).turned("x", 90).at(0, -.006, .005))
    g.join(P.cyl(.045, .016, "lightgreen", 24, bevel=.004).turned("x", 90).at(0, -.026, .005))
    g.join(P.box(.24, .10, .018, mat, .005, (0, -.045, .222))).join(P.box(.17, .035, .012, "light", .002, (0, -.045, .209)))
    if fine():
        from .parts import letters
        g.join(letters("DOOR", .055, WHITE).turned("x", 90).at(0, -.0085, .125))
        for k in (-1, 1):                                       # it works both ways
            tri = [(-.026, 0), (.026, 0), (0, .036)] if k > 0 else [(-.026, 0), (0, -.036), (.026, 0)]
            g.join(P.slab(tri, 0, .004, WHITE).turned("x", 90).at(k*.045, -.008, -.105))
        for a in (-.095, .095):
            for b in (-.175, .175):
                g.join(P.cyl(.007, .006, STEEL, 6).turned("x", 90).at(a, -.006, b))
    turn = math.degrees(math.atan2(faces[0], -faces[1]))
    f = np.array(faces, float)
    ship.outside.join(g.turned("z", turn).at(x, y, z))
    ship.button(door, tuple(np.array(at)+f*.03))
    ship.lamp("light_"+door+"_button", tuple(np.array(at)+f*.12+(0, 0, .18)), "#FFE9C4", .5, 2.2, "cabin")


def collar(r, mat=STEEL, wide=None):
    """Where a pipe of radius r goes through a wall or into a machine: a bolted ring on z = 0. Put one at every pipe end."""
    w = wide or r*1.0
    m = P.lathe([(r, 0), (r+w, 0), (r+w, .010), (r+w*.45, .012), (r+w*.35, .035), (r, .035)], mat, 20)
    if fine():
        for a in np.linspace(0, 2*math.pi, 6, endpoint=False):
            m.join(P.cyl(max(.004, w*.16), .005, DARK, 6).at((r+w*.72)*math.cos(a), (r+w*.72)*math.sin(a), .010))
    return m


def clamp(r, stand=.05, mat=STEEL):
    """Saddle holding a pipe that runs along X at z = 0 to a wall at z = -stand. One every metre or so."""
    m = P.box(.03, r*2+.05, .006, mat, .002, (0, 0, -stand+.003)).join(P.box(.024, r*1.2, max(.004, stand-r), mat, .002, (0, 0, -(stand+r)/2)))
    return m.join(P.lathe([(r+.001, -.013), (r+.005, -.013), (r+.005, .013), (r+.001, .013)], mat, 20).turned("y", 90))


def drawer(w, h, mat, pull=DARK):
    """Drawer front, w x h, standing 18 mm out along -Y from y = 0, centred, with a finger pull and a card holder."""
    m = P.box(w-.008, .018, h-.008, mat, .003, (0, -.009, 0))
    if not fine():
        return m
    z = h*.08
    m.join(P.tube([(-.06, -.018, z), (-.06, -.045, z), (.06, -.045, z), (.06, -.018, z)], .0055, pull, 8, .015))
    if h > .13:
        y = -.018
        for bx, bz, sx, sz in ((0, .017, .066, .003), (0, -.017, .066, .003), (-.0315, 0, .003, .034), (.0315, 0, .003, .034)):
            m.join(P.box(sx, .004, sz, STEEL, 0, (bx, y-.002, h*.30+bz)))
        m.join(P.box(.060, .001, .031, WHITE, 0, (0, y-.0005, h*.30)))
    return m
