"""What is bolted on to a Tern at the yard: cargo, medical and escort. Everything else is the Tern's own, built by the same code.

`use()` picks the fit before anything is built. The other files ask here what is cut away, what is in the way, and what comes on top.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, parts as K, prims as P, rooms, rot, soft
from shipkit.mats import BLACK, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from .dims import *

FITS = ("cargo", "medical", "escort")
NOW = ""

# ---- cargo: two pods a side, each behind two rows of crates. The hull is open there, so a second row goes in behind the first
NICHES = [(15.36, 17.84), (19.26, 21.74)]
NICHE_X, NICHE_Z = 3.68, (LOW-.14, LOW_TOP)
PODS = [(14.50, 18.50), (18.62, 22.55)]
POD_X, POD_Z = 3.98, (-2.46, .60)
CRANE = (-1.46, 27.7)
# ---- medical: one long pod to starboard with a room in it
BAY = dict(s0=12.5, s1=21.5, x0=2.80, x1=4.98, top=.14)
BAY_POD = dict(s0=11.45, s1=22.5, x1=5.18, z=(-2.42, .62))
BAY_DOOR = (16.68, 17.80)                                 # from the hold, straight across to the ramp
RAMP_DOOR = (16.54, 17.94)
BAY_WINDOWS = [(13.3, 13.9), (14.7, 15.3), (19.0, 19.6), (20.3, 20.9)]
FLOODS = (14.3, 20.3)
# ---- escort
TURRET_2 = 13.5
PLATES = [(8.9, 10.9), (11.1, 13.1), (13.3, 15.3), (15.5, 17.5), (17.7, 19.7), (19.9, 21.9)]
BOX_S, BOX_X, BOX_Z = (13.6, 17.3), 3.95, -1.32           # missile boxes over the wing roots


def use(name):
    global NOW
    if name and name not in FITS:
        raise ValueError(f"no fit called {name}")
    NOW = name


def _hole(s0, s1, z0, z1, side):
    a, b = Q(s0, z0), Q(s0, z1)
    return (s0, s1, a, b) if side > 0 else (s0, s1, 1-b, 1-a)


def hull_holes():
    """Holes in the skin and in the hold's wall."""
    if NOW == "cargo":
        return [_hole(a, b, *NICHE_Z, side) for a, b in NICHES for side in (1, -1)]
    if NOW == "medical":
        return [_hole(*BAY_DOOR, LOW, LOW+2.0, 1)]
    return []


def wing_holes():
    """Where the top of the wing would come up through a pod's floor: (s0, s1, x0, x1)."""
    return [(a, b, 2.36, NICHE_X) for a, b in NICHES] if NOW == "cargo" else []


def far(ship):
    """From a distance, gratings are plain grey: what is added has to be paid for in separate surfaces."""
    if NOW and detail() == 1:
        for p in ship.parts:
            if p.name != "hull":
                p.f = [(f[0], "pal:#3E4043:.6:.3" if f[1] == "grate" else f[1], *f[2:]) for f in p.f]


def gaps():
    """(side, s0, s1): where the hold has no wall."""
    if NOW == "cargo":
        return [(side, a, b) for a, b in NICHES for side in (1, -1)]
    return [(1, *BAY_DOOR)] if NOW == "medical" else []


def open_wall(side, s0, s1):
    """Whether anything hung on the hold's wall between these would hang in a hole."""
    return any(sd == side and s0 < b-.02 and s1 > a+.02 for sd, a, b in gaps())


def under(s, q):
    """Whether something laid on the skin would be under what this fit adds."""
    x, _, z = HULL.point(s, q)
    if NOW == "cargo":
        return any(a < s < b for a, b in PODS) and z < POD_Z[1]+.05 or 11 < s < 17 and abs(x) < 1.1 and z > 2 or math.hypot(x-CRANE[0], s-CRANE[1]) < .4
    if NOW == "medical":
        return x > 0 and BAY_POD["s0"] < s < BAY_POD["s1"] and z < .68
    if NOW == "escort":
        return PLATES[0][0] < s < PLATES[-1][1] and -2 < z < .66 or abs(x) < .7 and TURRET_2-1.7 < s < TURRET_2+.7
    return False


def bays(side):
    """Which of the six places along a side of the hold take crates."""
    return {"medical": range(3, 6) if side > 0 else range(6), "escort": range(4, 6)}.get(NOW, range(6))


def well(side, s0, s1):
    """The sunk floor for crates on this side."""
    return (19.2, s1) if NOW == "medical" and side > 0 else (s0, s1)


# ------------------------------------------------------------------ smooth pods
def _grow(d, cap):
    """How much of its full size a pod has, d metres from its end."""
    return 1.0 if d >= cap else (1-((cap-max(d, 0))/cap)**2.3)**(1/2.3)


def shell(s0, s1, base, top, low, high, uv, put, cap=.95, n=5.0, holes=(), only=None, mat="paint", ends=None):
    """Half a smooth pod, open where it meets the ship. base to top: how far it stands out. low to high: its edges on the ship.
    put(out, s, along): a place in the model. holes: (s0, s1, along0, along1). only: just the piece that fills that hole."""
    zc, zh = (low+high)/2, (high-low)/2
    step = (.42, 1.0, 2.6)[detail()]
    body = [s for h in holes or ([only] if only else []) for s in h[:2]]
    caps = [c*cap for c in ((0, .02, .08, .18, .32, .5, .75, 1), (0, .08, .32, 1), (0, .2, 1))[detail()]]
    ss = sorted({round(v, 4) for v in [s0+c for c in caps]+[s1-c for c in caps]+body+list(np.linspace(s0+cap, s1-cap, max(2, round((s1-s0-2*cap)/step)+1)))})
    edge = [b for h in holes or ([only] if only else []) for b in h[2:]]
    ts = np.linspace(-math.pi/2, math.pi/2, (19, 11, 7)[detail()])
    bs = sorted({round(float(np.sign(math.sin(t))*abs(math.sin(t))**(2/n)*zh+zc), 4) for t in ts} | {round(e, 4) for e in edge})
    def at(s, b):
        k = _grow(min(s-s0, s1-s), cap)
        c = max(0.0, 1-abs((b-zc)/zh)**n)**(1/n)
        return put(base+(top-base)*k*c, s, zc+(b-zc)*(.45+.55*k))
    inside = lambda s, b, h: h[0] < s < h[1] and h[2] < b < h[3]
    if only:
        ss, bs = [s for s in ss if only[0]-1e-6 <= s <= only[1]+1e-6], [b for b in bs if only[2]-1e-6 <= b <= only[3]+1e-6]
    m = Mesh()
    v, w = [at(s, b) for s in ss for b in bs], len(bs)
    f, u, green = [], [], []
    for i in range(len(ss)-1):
        for j in range(w-1):
            s, b = (ss[i]+ss[i+1])/2, (bs[j]+bs[j+1])/2
            if any(inside(s, b, h) for h in holes):
                continue
            f.append((i*w+j, (i+1)*w+j, (i+1)*w+j+1, i*w+j+1))
            part = lambda a, c: uv(1.7+(ss[a]-s0)*.9 % 9.2, .04+.9*(bs[c]-low)/(high-low))
            u.append([part(i, j), part(i+1, j), part(i+1, j+1), part(i, j+1)])
            green.append(ends and (s > s1-ends))
    for g in (False, True):
        mine = [k for k in range(len(f)) if bool(green[k]) == g]
        if mine:
            m.add(v, [f[k] for k in mine], ("paint:"+DGREEN) if g else mat, [u[k] for k in mine], smooth=True)
    return m


def seams(s_rings, s0, s1, base, top, low, high, put, n=5.0):
    """Panel gaps round a pod where it has its full size."""
    zc, zh = (low+high)/2, (high-low)/2
    m, gap = Mesh(), pal("#1D1B18", .8)
    bs = [float(np.sign(math.sin(t))*abs(math.sin(t))**(2/n)*zh+zc) for t in np.linspace(-1.45, 1.45, 23)]
    at = lambda s, b: put(base+(top-base)*max(0.0, 1-abs((b-zc)/zh)**n)**(1/n)+.0025, s, b)
    for s in s_rings:
        for a, b in zip(bs, bs[1:]):
            m.add([at(s-.004, a), at(s+.004, a), at(s+.004, b), at(s-.004, b)], [(0, 1, 2, 3)], gap)
    for b in (zc+zh*.55,):
        for a, c in zip(np.linspace(s0, s1, 13), np.linspace(s0, s1, 13)[1:]):
            m.add([at(a, b-.004), at(c, b-.004), at(c, b+.004), at(a, b+.004)], [(0, 1, 2, 3)], gap)
    return m


RIGHT = lambda out, s, z: (out, Y(s), z)
ROOF = lambda out, s, x: (-x, Y(s), out)                  # along runs to port, so that the faces look up


def say(text, high, mat, x, s, z, side):
    """Lettering on a flat side, read from outside."""
    m = np.array([[0, 0, side, x*side], [side, 0, 0, Y(s)], [0, 1, 0, z], [0, 0, 0, 1.0]])
    return K.letters(text, high, mat).moved(m)


def latches(ss, x, z, side):
    """Steel clamps that hold a pod to the hull."""
    m = Mesh()
    for s in ss:
        m.join(P.box(.26, .16, .05, STEEL, .012, (side*x, Y(s), z))).join(P.box(.07, .20, .07, YELLOW, .012, (side*(x+.10), Y(s), z+.02)))
    return m


def box_room(x0, x1, s0, s1, z0, z1, wall="lining", floor="deck", skip=()):
    """The inside faces of a box. skip: faces to leave open, of x0 x1 s0 s1."""
    c = {"x0": ((x0, s1), (x0, s0)), "x1": ((x1, s0), (x1, s1)), "s0": ((x0, s0), (x1, s0)), "s1": ((x1, s1), (x0, s1))}
    m = Mesh()
    for name, (a, b) in c.items():
        if name not in skip:
            m.add([(a[0], Y(a[1]), z0), (b[0], Y(b[1]), z0), (b[0], Y(b[1]), z1), (a[0], Y(a[1]), z1)], [(3, 2, 1, 0)], wall)
    m.add([(x0, Y(s0), z0), (x1, Y(s0), z0), (x1, Y(s1), z0), (x0, Y(s1), z0)], [(0, 1, 2, 3)], floor)
    m.add([(x0, Y(s0), z1), (x1, Y(s0), z1), (x1, Y(s1), z1), (x0, Y(s1), z1)], [(3, 2, 1, 0)], wall)
    return m


# ------------------------------------------------------------------ outside
def outside(ship, art, tools):
    """tools: what outside.py lends, because it imports this file."""
    if NOW:
        {"cargo": _cargo_out, "medical": _medical_out, "escort": _escort_out}[NOW](ship, art, tools)


def _both(m, side):
    return m if side > 0 else m.mirrored()


def _lump(ship, name, side, s0, s1, x0, x1, z0, z1):
    ship.shape(name, [(side*x, Y(s), z) for x, a, b in ((x0, s0, s1), (x1, s0+.6, s1-.6)) for s in (a, b) for z in (z0, z1)])


def _cargo_out(ship, art, tools):
    out, uv, ink = ship.outside, art["pod"].uv, pal("#2A2927", .5)
    for k, (a, b) in enumerate(PODS):
        for side in (1, -1):
            m = shell(a, b, 2.42, POD_X, *POD_Z, uv, RIGHT, ends=.95)
            if fine():
                m.join(seams((a+1.0, (a+b)/2, b-.95), a+1.0, b-.95, 2.42, POD_X, *POD_Z, RIGHT))
            out.join(_both(m, side))
            _lump(ship, f"side_pod_{'right' if side > 0 else 'left'}_{k+1}", side, a, b, 2.4, POD_X, *POD_Z)
            if not fine():
                continue
            out.join(latches((a+.9, b-.9), 2.86, POD_Z[1]-.06, side))
            out.join(say(f"CARGO {k*2+(1 if side > 0 else 2)}", .22, ink, POD_X+.002, (a+b)/2-(.62*side), -.55, side))
            out.join(_both(tools.grip(.3, YELLOW, stand=.06).moved(chain(T(POD_X-.005, Y(b-.95), -1.15), rot("y", 90))), side))
    # the long tank on the roof
    a, b = 11.0, 16.95
    m = shell(a, b, 2.62, 3.66, -.92, .92, uv, ROOF, cap=1.5, n=2.6, ends=1.5)
    if fine():
        m.join(seams((a+1.5, (a+b)/2, b-1.5), a+1.5, b-1.5, 2.62, 3.66, -.92, .92, ROOF, 2.6))
        for s in (12.9, 15.1):                            # straps over it, and the filler cap
            for t0, t1 in zip(np.linspace(-1.3, 1.3, 15), np.linspace(-1.3, 1.3, 15)[1:]):
                p = [(-.93*np.sign(math.sin(t))*abs(math.sin(t))**(2/2.6), 2.62+1.05*math.cos(t)**(2/2.6)) for t in (t0, t1)]
                m.add([(x, Y(s+d), z) for (x, z), d in ((p[0], -.05), (p[0], .05), (p[1], .05), (p[1], -.05))], [(0, 1, 2, 3)], STEEL)
        m.join(P.lathe([(.13, 0), (.13, .03), (.10, .035), (.10, .015), (0, .015)], STEEL, 20).at(0, Y(14), 3.665))
    out.join(m)
    ship.shape("roof_pod", [(x, Y(s), z) for s in (a+.5, b-.5) for x, z in ((-.9, 2.7), (.9, 2.7), (-.5, 3.6), (.5, 3.6))])
    if detail() < 2:
        _crane(ship)


def _crane(ship):
    """A loading crane beside the cargo door. It lies along the roof and swings out as the door comes down."""
    x, s = CRANE
    foot, top, reach = HULL.point(s, Q(s, 2.5, True))[2]-.15, 3.14, 5.3
    out = ship.outside
    out.join(P.cyl(.30, .10, DARK, 24).at(x, Y(s), 2.62)).join(P.cyl(.20, top-.12-foot, YELLOW, 20).at(x, Y(s), foot))
    for d in (-.24, .24):
        out.join(P.box(.05, .05, .5, DARK, .008, (x+d*.8, Y(s+d), 2.62)))
    post = ship.part("crane_post", (x, Y(s), top))
    post.join(P.cyl(.23, .10, DARK, 24).at(z=-.12)).join(P.box(.07, .30, .30, YELLOW, .02, (-.14, 0, .10))).join(P.box(.07, .30, .30, YELLOW, .02, (.14, 0, .10)))
    ship.moves(post, "door_cargo", turn=-90, axis="z", start=.30, end=.72)
    boom = ship.part("crane_boom", (x, Y(s), top+.12), post.name)
    g = P.cyl(.07, .36, STEEL, 14).turned("y", 90).at(-.18, 0, 0)
    g.join(P.box(.16, 2.9, .20, YELLOW, .02, (0, -1.35, 0))).join(P.box(.11, reach-2.6, .14, pal("#C9C2B4", .5), .012, (0, -(reach+2.6)/2+.02, 0)))
    g.join(P.box(.17, .10, .21, DARK, .01, (0, -2.78, 0))).join(P.box(.18, .22, .22, DARK, .02, (0, -reach, 0)))
    if fine():
        for y in np.arange(-.5, -2.6, -.42):              # lightening holes, as dark plates
            g.join(P.box(.164, .20, .09, DARK, 0, (0, y, 0)))
        g.join(P.rod((.0, -.35, -.17), (0, -1.7, -.13), .045, STEEL, 12)).join(P.rod((0, -.2, -.19), (0, -1.0, -.15), .065, GREY, 12))
        g.join(say("250 KG", .10, pal("#2A2927", .5), .0835, 17-1.4, .0, 1))
    boom.join(g)
    ship.moves(boom, "door_cargo", turn=-22, axis="x", start=.66, end=.88)
    hang = ship.part("crane_sheave", (x, Y(s-reach), top+.12), boom.name)
    hang.join(P.cyl(.09, .07, STEEL, 16).turned("y", 90).at(-.035, 0, 0))
    ship.moves(hang, "door_cargo", turn=22, axis="x", start=.66, end=.88)     # hangs straight whatever the boom does
    hook = ship.part("crane_hook", (x, Y(s-reach), top+.12), hang.name)
    hook.join(P.rod((0, 0, .02), (0, 0, -.16), .010, STEEL, 8)).join(P.box(.10, .10, .12, RED, .02, (0, 0, -.20)))
    if fine():
        hook.join(P.tube([(0, 0, -.25), (0, .055, -.31), (0, .025, -.38), (0, -.05, -.34)], .016, STEEL, 8, .03))
    ship.moves(hook, "door_cargo", slide=-.10, axis="z", start=.88)
    # what it rests on
    s2 = s-reach+.6
    out.join(P.box(.26, .10, .30, DARK, .015, (x, Y(s2), 2.86))).join(P.box(.05, .12, .14, YELLOW, .01, (x-.12, Y(s2), 3.06)))


def _medical_out(ship, art, tools):
    out, uv, p = ship.outside, art["pod"].uv, BAY_POD
    door = (*RAMP_DOOR, LOW, LOW+2.1)
    wins = [(a, b, -.62, -.12) for a, b in BAY_WINDOWS]
    args = (p["s0"], p["s1"], 2.42, p["x1"], *p["z"], uv, RIGHT)
    far = detail() == 2
    m = shell(*args, holes=[] if far else [door, *wins], cap=1.05, n=6, ends=1.05)
    if fine():
        for g in (seams((12.6, 16.1, 18.4, 21.4), 12.6, 16.1, 2.42, p["x1"], *p["z"], RIGHT, 6), seams((), 18.4, 21.4, 2.42, p["x1"], *p["z"], RIGHT, 6)):
            m.join(g)
    out.join(m)
    _lump(ship, "sick_bay_pod", 1, p["s0"], p["s1"], 2.4, p["x1"], *p["z"])
    if far:
        return
    for a, b, c, d in wins:                               # glass and a frame, as on the hull
        out.join(P.box(.02, b-a, d-c, "glass", 0, (p["x1"]-.05, Y((a+b)/2), (c+d)/2)))
        for s, z, w, h in (((a+b)/2, c, b-a+.06, .06), ((a+b)/2, d, b-a+.06, .06), (a, (c+d)/2, .06, d-c+.06), (b, (c+d)/2, .06, d-c+.06)):
            out.join(P.box(.17, w, h, pal("#6B655E", .55), .012, (p["x1"]-.07, Y(s), z)))
    out.join(latches((12.7, 15.4, 19.0, 21.3), 2.86, p["z"][1]-.06, 1))
    green = pal(DGREEN, .5)
    out.join(say("SICK BAY", .24, green, p["x1"]+.002, 19.95, .10, 1))
    for s in (12.75,):                                    # a green cross
        out.join(P.box(.012, .42, .14, green, 0, (p["x1"]+.002, Y(s), -.37))).join(P.box(.012, .14, .42, green, 0, (p["x1"]+.002, Y(s), -.37)))
    _ramp(ship, "door_medical", "treatment", shell(*args, only=door, cap=1.05, n=6), door, p["x1"]-.05)
    # floodlights: they stand up with the gear down, and light the ramp
    for i, s in enumerate(FLOODS):
        x = 1.72
        z = float(np.interp(x, *zip(*sorted((HULL.point(s, q)[0], HULL.point(s, q)[2]) for q in np.linspace(.3, .49, 40)))))
        out.join(P.box(.22, .30, .16, DARK, .02, (x, Y(s), z+.03)))
        mast = ship.part(f"floodlight_{i+1}", (x, Y(s), z+.16))
        mast.join(P.cyl(.05, .24, STEEL, 14).turned("y", 90).at(-.12, 0, 0)).join(P.cyl(.035, 1.25, YELLOW, 12))
        head = P.box(.14, .52, .26, DARK, .02).join(P.box(.012, .46, .20, "light", 0, (.074, 0, 0)))
        if fine():
            head.join(P.box(.05, .03, .30, STEEL, .006, (-.02, .275, 0))).join(P.box(.05, .03, .30, STEEL, .006, (-.02, -.275, 0)))
        mast.join(head.turned("y", 35).at(.06, 0, 1.34))
        ship.moves(mast, "gear", turn=90, axis="x", start=.3, end=.8, rest=1)
        ship.lamp(f"light_landing_flood_{i+1}", (x+.22, Y(s), z+1.43), "#F4F6FF", 3, 22, "landing", spot=(.72, 0, -.69))


def _ramp(ship, name, room, skin, door, x):
    """A way down for a stretcher: the door folds level over the wing, then two leaves unfold to the ground. As the cargo door, to starboard."""
    s0, s1, z0, z1 = door
    sm, H = (s0+s1)/2, z1-z0
    flat, sill = 87, z0+.075                              # a little up and a little over, to pass above the edge of the wing
    hinge = np.array([x, Y(sm), sill])
    d = ship.part(name, tuple(hinge))
    d.join(skin, T(*-hinge))
    w = s1-s0-.12
    H -= .075
    d.join(P.box(.05, w, H-.10, "grate", .01, (-.02, 0, H/2))).join(P.box(.05, w, .05, K.HOSE, 0, (.015, 0, H-.03))).join(P.box(.04, w, .05, K.HOSE, 0, (.015, 0, .03)))
    for y in (-w/2, w/2):
        d.join(P.box(.05, .04, H-.06, K.HOSE, 0, (.015, y, H/2)))
    ship.moves(d, name, turn=flat, axis="y", start=0, end=.45)
    leaf_l, drop = 1.97, 32.5
    A = ship.part(name+"_leaf_1", tuple(hinge+[-.10, 0, H-.02]), d.name)
    B = ship.part(name+"_leaf_2", tuple(np.array(A.pivot)+[-.07, 0, -leaf_l]), A.name)
    for p, s in ((A, -1), (B, 1)):
        g = P.box(.055, w-.06, leaf_l, "grate", .01, (0, 0, s*leaf_l/2))
        for y in (-w/2+.06, w/2-.06):
            g.join(P.box(.062, .05, leaf_l, YELLOW, .006, (0, y, s*leaf_l/2)))
        for k in range(6 if fine() else 0):
            g.join(P.box(.075, w-.26, .03, DARK, .004, (0, 0, s*(k+.6)*leaf_l/6)))
        p.join(g)
    ship.moves(A, name, turn=270+drop-flat, axis="y", start=.4, end=.85)
    ship.moves(B, name, turn=-180, axis="y", start=.55, end=1)
    ship.door(name, (x, hinge[1], z0), (s1-s0, 2.1), (room, "outside"), True, seconds=6)
    ship.solid((x-.01, hinge[1], z0+1.05), (.12, s1-s0, 2.1), door=name)
    t = math.radians(90-flat)
    ex, ez = x+H*math.cos(t), sill+.05+H*math.sin(t)
    ship.solid(((x+ex)/2-.1, hinge[1], (sill+ez)/2-.03), (H+.25, w, .10), rot("y", flat-90), "ramp", name, "open")
    m = rot("y", drop)
    n = m[:3, :3] @ np.array([0, 0, 1])
    along = np.array([math.cos(math.radians(drop)), 0, -math.sin(math.radians(drop))])
    c = np.array([ex, hinge[1], ez])+along*leaf_l-n*.04
    ship.solid(tuple(c), (2*leaf_l+.1, w, .08), m, "ramp", name, "open")
    end = np.array([ex, 0, ez])+along*2*leaf_l
    ship.entry("stretcher_ramp", (end[0]+.9, hinge[1], GROUND), name)
    at = (5.02, Y(18.75), -2.62)                          # a button under the edge of the wing
    ship.outside.join(P.box(.16, .16, .22, YELLOW, .02, at)).join(P.cyl(.045, .03, "lightgreen", 14).turned("y", 90).at(at[0]+.08, at[1], at[2]))
    ship.button(name, (at[0]+.1, at[1], at[2]))


def _escort_out(ship, art, tools):
    out = ship.outside
    steel, dark = "paint:#6B655E", pal("#24221F", .8)
    z = [-1.92, .58] if detail() == 2 else [-1.92, -1.35, -.70, -.05, .58]
    for a, b in ([(PLATES[0][0], PLATES[-1][1])] if detail() == 2 else PLATES):
        for side in (1, -1):
            ring = [(a, z[0]), (b, z[0]), (b, z[-1]), (a, z[-1])]
            q = [Q((a+b)/2, v) for v in z]
            up = .075
            m = HULL.skin([a+.03, b-.03], [q[0]+.002]+q[1:-1]+[q[-1]-.002], steel, art["hull"].uv, None or (), out=up)
            lo, hi = [HULL.point(s, v, -.01) for s in (a, b) for v in q], [HULL.point(s, v, up) for s, c in ((a, .03), (b, -.03)) for v in q]
            hi = [(h[0], h[1]+(.03 if k < len(q) else -.03), h[2]) for k, h in enumerate(hi)]
            n = len(q)
            for i, way in ((0, 1), (1, -1)):              # bevelled ends and edges
                for j in range(n-1):
                    f = (i*n+j, 2*n+i*n+j, 2*n+i*n+j+1, i*n+j+1)
                    m.add(lo+hi, [f if way > 0 else f[::-1]], dark)
            for j, way in ((0, 1), (n-1, -1)):
                f = (j, n+j, 3*n+j, 2*n+j)
                m.add(lo+hi, [f if way > 0 else f[::-1]], dark)
            if fine():
                for s in (a+.16, (a+b)/2, b-.16):
                    for v in (z[0]+.14, z[-1]-.14):
                        m.join(P.cyl(.032, .018, STEEL, 6), tools.on_hull(s, Q(s, v), up))
            out.join(_both(m, side))
    for side in (1, -1):
        _missiles(ship, side)
    if detail() < 2:
        tools.turret(ship, 2, TURRET_2)


def _missiles(ship, side):
    """A box of two missiles on a pylon over the wing root, with covers that they break."""
    (a, b), x, z = BOX_S, BOX_X, BOX_Z
    m = P.box(1.06, b-a-.2, .62, "paint:#6B655E", .05, (x, Y((a+b)/2-.1), z))
    for d in (-.26, .26):
        m.join(P.cyl(.235, .22, DARK, 28).turned("x", -90).at(x+d, Y(b-.22), z)).join(P.cyl(.19, .05, ORANGE, 28, r2=.12).turned("x", -90).at(x+d, Y(b-.002), z))
        m.join(P.cyl(.21, .06, BLACK, 24).turned("x", 90).at(x+d, Y(a+.01), z))
    for s in (a+.7, b-.9):                                # feet on the wing
        m.join(P.box(.50, .36, .62, pal("#6B655E", .55), .03, (x, Y(s), z-.55)))
    if fine():
        for s in (a+.35, (a+b)/2-.1, b-.55):
            m.join(P.box(1.09, .07, .65, DARK, .01, (x, Y(s), z)))
        m.join(P.box(.5, .3, .02, YELLOW, .004, (x, Y((a+b)/2+.5), z+.315)))
    ship.outside.join(_both(m, side))
    if fine():
        ship.outside.join(say("TALLY", .16, pal(OFFWHITE, .5), x+.535, (a+b)/2-(.95 if side > 0 else -.95)+.25*side, z-.06, side))
    ship.shape(f"missile_box_{'right' if side > 0 else 'left'}", [(side*(x+i*.53), Y(s), z+j*.32) for i in (-1, 1) for s in (a, b) for j in (-1, 1)])


# ------------------------------------------------------------------ inside
def inside(k):
    if NOW:
        {"cargo": _cargo_in, "medical": _medical_in, "escort": _escort_in}[NOW](k)


def slots_behind(ship, height):
    """Places in the pods. They come first, because what is loaded first has to go in behind."""
    if NOW == "cargo":
        for a, _ in NICHES:
            for i in (0, 1):
                for side in (1, -1):
                    for lvl in (0, 1):
                        ship.crate_slot((side*3.02, Y(a-.06+1.3*i+.65), NICHE_Z[0]+height*lvl))


def _cargo_in(k):
    ship, (z0, z1) = k.ship, NICHE_Z
    for a, b in NICHES:
        for side in (1, -1):
            m = box_room(2.40, NICHE_X, a, b, z0, z1+.02, "ribbed", "deck", skip=("x0",))
            for s in (a+1.24,):
                m.join(P.box(.05, .09, z1-z0, pal("#D3CFC6", .5), .01, (NICHE_X-.025, Y(s), (z0+z1)/2)))
            for z in (LOW+.55, LOW+1.5):                  # strap rails on the back wall
                m.join(P.box(.03, b-a-.1, .08, GREEN, .008, (NICHE_X-.03, Y((a+b)/2), z)))
            m.join(P.box(.045, .8, .09, GREY, .01, (2.385, Y((a+b)/2), z1-.01))).join(P.box(.04, .7, .012, "light", 0, (2.385, Y((a+b)/2), z1-.06)))
            k.ins.join(_both(m, side))
            lo = lambda p, q: sorted((side*p, side*q))
            k.solid(*lo(NICHE_X, NICHE_X+.2), a, b, z0, z1, "wall")
            k.solid(*lo(2.45, NICHE_X), a-.2, a, z0, z1, "wall")
            k.solid(*lo(2.45, NICHE_X), b, b+.2, z0, z1, "wall")
            k.solid(*lo(2.45, NICHE_X), a, b, z0-.12, z0, "floor")
            k.solid(*lo(2.40, NICHE_X), a, b, z1+.02, z1+.14, "wall")


def _stretcher_bed(k, I, a, b):
    """A bed for somebody carried in, along the outer wall, its head forward."""
    x0, x1 = 4.14, 4.92
    k.b(x0, x1, a, b, LOW+.55, LOW+.65, I.CREAM, .02)
    k.b(x0+.08, x1, a+.2, b-.2, LOW-.005, LOW+.55, GREY, .02)
    k.solid(x0, x1+.06, a, b, LOW, LOW+.77)
    k.put(soft.bedding(.72, b-a-.12, "woolsage", .11, .012, 2, .44, puff=.11), (x0+x1)/2, (a+b)/2, LOW+.65)
    for s in (a+.3, b-.3):
        k.b(x0, x0+.035, s-.03, s+.03, LOW+.38, LOW+.57, ORANGE, .005)
    for s in (a, b):
        k.tube([(x0+.03, s, LOW+.3), (x0+.03, s, LOW+.86), (x1-.03, s, LOW+.86), (x1-.03, s, LOW+.3)], .016, STEEL, 8, .05)


def _medical_in(k):
    from . import inside_parts as I
    ship, B, z0, z1 = k.ship, BAY, LOW, BAY["top"]
    x0, x1, s0, s1 = B["x0"], B["x1"], B["s0"], B["s1"]
    d0, d1, r0, r1 = *BAY_DOOR, *RAMP_DOOR
    k.ins.join(box_room(x0, x1, s0, s1, z0, z1, skip=("x0", "x1")))
    wall = lambda x, a, b, lo, hi, way: k.ins.add(*(lambda v: (v, [(0, 1, 2, 3) if way > 0 else (3, 2, 1, 0)], "lining"))(
        [(x, Y(a), lo), (x, Y(b), lo), (x, Y(b), hi), (x, Y(a), hi)]))
    for a, b, lo in ((s0, d0, z0), (d1, s1, z0), (d0, d1, z0+2.0)):
        wall(x0, a, b, lo, z1, 1)
    for a, b, lo in ((r0, r1, z0+2.1),):
        wall(x1, a, b, lo, z1, -1)
    cuts = [s0]+[v for w in BAY_WINDOWS[:2] for v in w]+[r0]
    ends = [[(cuts[i], cuts[i+1]) for i in range(0, 5, 2)], [(r1, BAY_WINDOWS[2][0]), (BAY_WINDOWS[2][1], BAY_WINDOWS[3][0]), (BAY_WINDOWS[3][1], s1)]]
    for a, b in ends[0]+ends[1]:
        wall(x1, a, b, z0, z1, -1)
    for a, b in BAY_WINDOWS:
        wall(x1, a, b, z0, -.62, -1); wall(x1, a, b, -.12, z1, -1)
        for s in (a, b):
            k.b(x1-.02, x1+.10, s-.02, s+.02, -.64, -.10, GREY, .004)
        for z in (-.62, -.12):
            k.b(x1-.02, x1+.10, a-.02, b+.02, z-.02, z+.02, GREY, .004)
    # the way in from the hold, and the frame of the ramp door
    for s in (d0, d1):
        k.b(2.40, x0+.03, s-.035, s+.035, z0, z0+2.03, GREEN, .008)
    k.b(2.40, x0+.03, d0-.035, d1+.035, z0+1.97, z0+2.03, GREEN, .008)
    k.b(2.40, x0+.02, d0, d1, z0-.03, z0+.004, STEEL, 0)
    for s in (r0, r1):
        k.b(x1-.05, x1+.07, s-.04, s+.04, z0, z0+2.12, YELLOW, .008)
    k.b(x1-.05, x1+.07, r0, r1, z0+2.08, z0+2.13, YELLOW, .008)
    leaf = ship.part("door_treatment", (x0+.075, Y((d0+d1)/2), z0), where="inside")
    leaf.join(P.door_leaf(d1-d0-.02, 1.95, "lining", GREEN).turned("z", 90))
    flat = min(1, .05/max(abs(v[0]) for v in leaf.v))     # thin enough to slide between the wall and the handrail
    leaf.v = [(x*flat, y, z) for x, y, z in leaf.v]
    ship.moves(leaf, "door_treatment", slide=d1-d0+.02, axis="y")
    ship.door("door_treatment", (x0, Y((d0+d1)/2), z0), (d1-d0, 2.0), ("hold", "treatment"), True)
    ship.solid((x0+.05, Y((d0+d1)/2), z0+1), (.12, d1-d0, 2.0), door="door_treatment")
    k.b(x0+.01, x0+.13, d0, d1+1.16, z0+1.99, z0+2.05, GREY, .01)          # the rail it slides on

    ship.room("treatment", "Treatment bay", (x0, Y(s0), z0), (x1, Y(s1), z1), 0)
    k.solid(x0-.18, x1+.2, s0, s1, z0-.12, z0, "floor")      # clear of the crates in the hold
    k.solid(2.2, x0-.18, d0-.1, d1+.1, z0-.12, z0, "floor")
    k.solid(x0, x1+.2, s0, s1, z1, z1+.12, "wall")
    for a, b in ((s0, d0), (d1, s1)):
        k.solid(x0-.12, x0, a, b, z0, z1, "wall")
    for a, b in ((s0, r0), (r1, s1)):
        k.solid(x1, x1+.12, a, b, z0, z1, "wall")
    k.solid(x0-.2, x0, d0, d1, z0+2.0, z1+.1, "wall")
    k.solid(x1, x1+.12, r0, r1, z0+2.1, z1+.1, "wall")
    for a, b in ((s0-.12, s0), (s1, s1+.12)):
        k.solid(x0, x1, a, b, z0, z1, "wall")

    # three beds and everything within reach of them
    for a, b in ((13.05, 14.95), (19.05, 20.95)):
        _stretcher_bed(k, I, a, b)
    k.term("treatment_bed_1", 4.14, 14.0, LOW+.7, "bed", (-1, 0, 0))
    k.term("treatment_bed_2", 4.14, 20.0, LOW+.7, "bed", (-1, 0, 0))
    for s in (14.3, 19.95):                               # a monitor by each head
        scr = P.box(.42, .05, .30, DARK, .012).join(P.box(.38, .004, .26, BLACK, 0, (0, -.027, 0)))
        for i, (c, z) in enumerate((("lightgreen", .07), ("lightamber", 0), ("light", -.07))):
            scr.join(P.tube([(-.16+.030*j, -.031, z+(.0 if (j+i) % 4 else .04)) for j in range(9)], .003, c, 5))
        k.put(scr, x1-.03, s, -.36, -90)
    # cupboards across both ends
    for s, forward in ((s0, True), (s1, False)):
        a, b = (s, s+.42) if forward else (s-.42, s)
        f = b if forward else a
        k.bs(x0+.05, 4.05, a, b, LOW, LOW+.95, I.CREAM, .01)
        k.b(x0+.03, 4.07, a, b+(.03 if forward else 0), LOW+.95, LOW+.985, I.WORKTOP, .008)
        for i in range(3):
            for j in range(2):
                k.frontx(f, x0+.05+.4*i, x0+.45+.4*i, LOW+.08+.43*j, LOW+.50+.43*j, forward, handle="top")
        for i in range(3):
            k.put(I.bottle(.03, .13, (WHITE, ORANGE, I.CREAM)[i]), x0+.3+.1*i, (a+b)/2, LOW+.985)
    k.term("treatment", 3.4, s1-.45, LOW+1.1, "medical", (0, -1, 0))
    cross = P.box(.2, .008, .06, GREEN, 0).join(P.box(.06, .012, .2, GREEN, 0))
    for s in (15.9,):
        k.put(P.box(.3, .006, .3, WHITE, .004).join(cross.at(0, -.006, 0)), x0+.003, s, -.45, 90)
    for a, b in ((s0+.45, d0-.1), (d1+1.25, s1-.45)):     # a green line, and a rail to hold on to
        k.b(x0, x0+.012, a, b, LOW+1.28, LOW+1.36, GREEN, 0)
        k.b(x0, x0+.02, a, b, LOW, LOW+.12, GREY, 0)
    k.tube([(x0, 19.1, LOW+.95), (x0+.07, 19.1, LOW+.95), (x0+.07, 20.9, LOW+.95), (x0, 20.9, LOW+.95)], .018, GREEN, 8, .03)
    # a folded stretcher on the inner wall
    for z in (LOW+.55, LOW+1.05):
        k.rod((x0+.10, 13.4, z), (x0+.10, 15.4, z), .018, STEEL)
        for s, way in ((13.4, 90), (15.4, -90)):          # rounded grips
            k.ins.join(P.lathe([(.024, -.16), (.026, 0), (.018, .016), (0, .022)], DARK, 12).turned("x", way).at(x0+.10, Y(s), z))
    k.b(x0+.06, x0+.09, 13.55, 15.25, LOW+.56, LOW+1.04, ORANGE, .01)
    for s in (13.8, 15.0):
        k.b(x0, x0+.14, s-.02, s+.02, LOW+.48, LOW+1.12, DARK, .006)
    k.strips((3.9,), (14.2, 17.24, 20.2), z1-.005, 1.1)
    for i, s in enumerate((14.4, 19.6)):
        k.lamp(f"treatment_{i+1}", 3.8, s, -.1, energy=1.1, reach=5.5)


def _escort_in(k):
    """Ammunition and missiles where the first four rows of crates were."""
    from . import inside_parts as I
    for side in (1, -1):
        for i in range(4):
            a, b = 15.34+1.3*i, 16.56+1.3*i
            x0, x1 = sorted((side*1.16, side*2.34))
            k.bs(x0, x1, a, b, LOW-.2, -.02, pal("#5E6157", .6) if i < 2 else pal("#6B655E", .6), .02)
            for j in range(4):
                z = LOW-.10+.49*j
                k.put(I.front(b-a-.08, .45, pal("#7A7D70", .55) if i < 2 else GREY, "top", YELLOW), side*1.16, (a+b)/2, z+.225, -90*side)
            k.put(I.label(.34, .09, YELLOW, text="Shells" if i < 2 else "Spares"), side*1.13, (a+b)/2, -.09, -90*side)
