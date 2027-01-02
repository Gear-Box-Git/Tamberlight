"""What people brought aboard the Patience: cargo under nets, drums, paperwork, bags, trays and signs.

`furnish` runs after every room is fitted out and before the walls are dressed, so that nothing hangs behind a
thing that stands there. Walkways, doors, seats, cargo places and controls stay clear: a person is 0.6 m wide.
"""
import math
import numpy as np
from shipkit import Mesh, fine, fittings as F, prims as P, things as H
from shipkit.mats import STEEL, pal
from shipkit.print import printed
from stoat import ostrell as O
from . import kit as K
from .outfit import words

D5, D4, D3, D2, CAP, BRIDGE = -16.5, -13.0, -9.5, -6.0, 23.3, 26.8
OLIVE, SLATE, TIMBER, NET = pal("#5B6250", .95), pal("#50585C", .75), pal("#A9834A", .8), pal("#7D7053", .8)
PAPER, HIDE = K.FACE, O.SEAT

# stretches of wall that `furnish` hangs something wide on: no frame stands there, or it would cut through the picture
CLEAR = {"galley": [("y-", -10.4, -8.3)], "stair": [("y+", -3.3, -1.5)], "fuel_dock": [("x-", -69.3, -67.5), ("x+", -64.8, -63.2)], "magazine": [("x-", -66.8, -65.2), ("x-", -64.1, -61.9)],
         "engine_control": [("y-", -4.4, -2.4), ("x+", -70.2, -67.8)], "port_lock": [("y+", -35.9, -33.9), ("x+", 20.4, 21.4)], "port_passage": [("x-", 1.6, 3.2), ("x+", 8.8, 10.4)],
         "ready_room": [("x+", -64.6, -62.2)], "flight_control": [("x-", -63.8, -61.4)], "stores": [("y+", 8.5, 10.3)], "bunks": [("y+", -14.6, -12.4), ("x+", -64.9, -63.1)],
         "sick_bay": [("x-", -62.3, -60.5)], "washroom": [("y+", -4.6, -2.0), ("x-", -67.3, -66.2)], "captains_cabin": [("y-", -7.1, -5.9), ("x+", -59.7, -58.5)], "bridge": [("y-", -.5, 1.7)]}


def up(text, h, mat=O.TAG, space=None):
    """Words on a wall thing, facing -Y."""
    return (words(text, h, mat, space) if space else words(text, h, mat)).turned("x", 90)


def notice(lines, w, h, back=O.DGREY, ink=O.TAG, size=.075):
    """Bolted plate with a line or more of words, the first one bigger. At least w wide, and wide enough for its words."""
    rows = [up(t, size if i else size*1.25, ink) for i, t in enumerate(lines)]
    w = max([w]+[max(v[0] for v in r.v)-min(v[0] for v in r.v)+size*2.4 for r in rows if r.v])
    m = K.box(0, -.01, 0, w, .02, h, back).join(K.screws(K.corners(w, h, -.02, .025)))
    for i, r in enumerate(rows):
        m.join(r.at(0, -.0235, h*(.5-(i+.5)/len(rows))*.86))
    return m


def sheets(w, h, seed, n=7):
    """A cork board with papers pinned to it."""
    m, rng = K.board(w, h), np.random.default_rng(seed)
    cols = max(2, int(w/.30))
    for i in range(n):
        x, z = -w/2+w*(i % cols+.5)/cols, h*(.22 if i < cols else -.24)
        if i >= cols*2:
            break
        m.join(printed("ostrell", f"tag_{(seed*5+i*7) % 24+1:02d}", hold="flat", shadow=False, scale=float(rng.uniform(1.4, 1.9))).turned("y", float(rng.uniform(-5, 5))).at(x+float(rng.uniform(-.03, .03)), -.0215, z)).join(K.quad(x, -.026, z+.045, .016, .016, (O.RED, O.YELLOW, "sage")[i % 3]))
    return m


# ------------------------------------------------------------------ things that stand on the deck
def pallet(w=1.2, d=1.0):
    m = Mesh()
    m.join(K.box(0, 0, .125, w, d, .022, TIMBER))
    for y in (-d/2+.05, 0, d/2-.05):
        m.join(K.box(0, y, .057, w, .09, .114, TIMBER))
    return m


def stack(seed, w=1.2, d=1.0, h=1.1, net=True):
    """Cases on a pallet, held down by a cargo net or by straps."""
    rng, m, z, k = np.random.default_rng(seed), pallet(w, d), .136, 0
    while z < h-.2:
        hh = float(rng.choice((.30, .36, .44)))
        cut = float(rng.choice((.5, .42, .58)))
        for a, b in ((0, cut), (cut, 1)):
            c = (OLIVE, O.RIB, SLATE, O.DGREY, NET)[int(rng.integers(5))]
            m.join(K.carton((b-a)*(w-.10)-.02, d-.12, hh, c, 0, seed*3+k).at(-w/2+.05+(a+b)/2*(w-.10), float(rng.uniform(-.015, .015)), z))
            k += 1
        z += hh*.99
    if not fine():
        return m
    if net:
        for i in range(6):
            x = -w/2+.02+i*(w-.04)/5
            m.join(strap([(x, -d/2+.02, .10), (x, -d/2+.02, z+.02), (x, d/2-.02, z+.02), (x, d/2-.02, .10)], .022, NET))
        for i in range(1, 4):
            q = .10+i*(z-.12)/3.4
            m.join(loop(w-.01, d-.01, q, .022, NET))
    else:
        for x in (-w*.27, w*.27):
            m.join(strap([(x, -d/2+.03, .05), (x, -d/2+.03, z+.012), (x, d/2-.03, z+.012), (x, d/2-.03, .05)], .05, O.ORANGE)).join(K.box(x, -d/2+.01, z*.55, .07, .03, .12, STEEL))
    return m


def strap(points, w, mat):
    """Flat webbing through points, seen from outside, in a plane of constant X."""
    m = Mesh()
    for (x, y0, z0), (_, y1, z1) in zip(points, points[1:]):
        v = [(x-w/2, y0, z0), (x+w/2, y0, z0), (x+w/2, y1, z1), (x-w/2, y1, z1)]
        m.add(v, [(0, 1, 2, 3)], mat)
    return m


def loop(w, d, z, h, mat):
    m = Mesh()
    p = [(-w/2, -d/2), (w/2, -d/2), (w/2, d/2), (-w/2, d/2)]
    for (a, b), (c, e) in zip(p, p[1:]+p[:1]):
        m.add([(a, b, z), (c, e, z), (c, e, z+h), (a, b, z+h)], [(0, 1, 2, 3)], mat)
    return m


def drum(mat, h=.88, r=.29):
    """Steel drum with two rolling hoops, a rim and two bungs."""
    m = K.lathe([(r, 0), (r, h), (r-.02, h), (r-.02, h-.02), (0, h-.02)], mat, 16)
    for z in (.295, .585):
        m.join(K.lathe([(r, z-.02), (r+.013, z), (r, z+.02)], mat, 16))
    return m.join(K.cyl(.035, .012, STEEL, 6).at(r*.55, 0, h-.02)).join(K.quad(0, 0, 0, .035, .035, STEEL, -90).at(-r*.6, .05, h-.014))


def drums(cols, label=None):
    """Drums in a yellow tray that catches what they spill."""
    w, d = len(cols)*.64+.10, .74
    m = K.box(0, 0, .06, w, d, .12, O.YELLOW).join(K.box(0, 0, .123, w-.06, d-.06, .006, "grate"))
    for i, c in enumerate(cols):
        m.join(drum(c).turned("z", i*50).at(-w/2+.05+.64*(i+.5), 0, .126))
    if label:
        m.join(up(label, .065, O.BLACK).at(0, -d/2-.003, .03))
    return m


def rocket(ln=2.5):
    """A spare engine lashed in its cradle, bell towards +X, on four castors."""
    m = Mesh()
    for y in (-.48, .48):
        m.join(K.box(0, y, .30, ln+.2, .10, .10, O.YELLOW))
        for x in (-ln/2, ln/2):
            m.join(K.cyl(.10, .07, O.BLACK, 14).turned("x", 90).at(x, y+.035, .10)).join(K.box(x, y, .22, .12, .12, .07, STEEL))
    for x in (-ln*.32, ln*.16):
        m.join(K.box(x, 0, .34, .12, 1.06, .10, O.YELLOW))
        for s in (-1, 1):
            m.join(P.box(.10, .08, .52, O.YELLOW).turned("x", s*28).at(x, s*.33, .56))
        m.join(K.lathe([(.36, -.05), (.375, -.05), (.375, .05), (.36, .05)], STEEL, 20).turned("y", 90).at(x, 0, .88))
    eng = K.lathe([(0, -ln/2), (.22, -ln/2), (.30, -ln/2+.10), (.35, -ln/2+.20), (.35, .55), (.28, .70), (.16, .82), (.17, .90), (.28, 1.02), (.40, 1.20), (.46, ln/2+.18)], [O.DGREY, O.DGREY, "bare", "bare", "bare", K.CAST, K.CAST, K.COPPER, K.COPPER, K.COPPER], 24)
    eng.join(K.lathe([(.46, ln/2+.18), (.445, ln/2+.18), (.38, 1.20), (.26, 1.02), (.14, .88), (0, .86)], O.BLACK, 24))
    for z in (-.7, -.1, .5):
        eng.join(K.lathe([(.35, z-.03), (.385, z-.03), (.385, z+.03), (.35, z+.03)], O.DGREY, 20))
    m.join(eng.turned("y", 90).at(0, 0, .88))
    for s in (-1, 1):                                            # the two feeds and the pump between them
        m.join(K.tube([(-.95, s*.20, 1.18), (-.95, s*.20, 1.36), (.35, s*.20, 1.36), (.62, s*.14, 1.06)], .045, (O.RED, "bare")[s > 0], 8, .10))
    return m.join(K.rod((-.55, -.24, 1.34), (-.55, .24, 1.34), .12, K.CAST, 14)).join(K.box(-.15, 0, 1.33, .34, .26, .20, O.DGREY)).join(K.box(.15, 0, 1.27, .05, .20, .20, STEEL))


def steps(h=2.2):
    """Wheeled steps for reaching the top of a ship: treads rise to +Y, with a platform and rails."""
    n, m = round(h/.25), Mesh()
    run, top = n*.24, h
    for s in (-1, 1):
        m.join(K.tube([(s*.38, -run/2-.1, .10), (s*.38, run/2-.1, top-.05), (s*.38, run/2+.75, top-.05)], .03, O.YELLOW, 8, .02))
        m.join(K.rod((s*.38, run/2+.72, .12), (s*.38, run/2+.72, top), .03, O.YELLOW, 8)).join(K.rod((s*.38, run/2-.1, .12), (s*.38, run/2-.1, top), .03, O.YELLOW, 8)).join(K.rod((s*.38, -run/2-.1, .13), (s*.38, run/2+.72, .13), .03, O.YELLOW, 8))
        m.join(K.tube([(s*.40, -run/2+.05, .30), (s*.40, -run/2-.05, 1.15), (s*.40, run/2-.1, top+1.0), (s*.40, run/2+.72, top+1.0), (s*.40, run/2+.72, top)], .02, O.YELLOW, 8, .08)).join(K.rod((s*.40, run/2-.1, top), (s*.40, run/2-.1, top+1.0), .016, O.YELLOW, 6))
        for y in (-run/2, run/2+.70):
            m.join(K.cyl(.10, .05, O.BLACK, 7).turned("x", 90).turned("z", 90).at(s*.44+.025, y, .10))
    for k in range(n-1):
        m.join(K.box(0, -run/2+.02+k*.24, .24+k*.25, .74, .22, .03, "grate"))
    return m.join(K.box(0, run/2+.31, top-.02, .76, .86, .04, "grate")).join(K.rod((-.4, run/2+.72, top+1.0), (.4, run/2+.72, top+1.0), .02, O.YELLOW, 8)).join(K.rod((-.38, run/2-.1, .9), (.38, run/2+.72, .5), .014, O.YELLOW, 6))


def pump():
    """Transfer pump on a skid: motor, casing, pipe stubs, gauges, 1.5 x 0.8."""
    m = K.box(0, 0, .06, 1.5, .8, .12, O.DGREY)
    m.join(K.rod((-.62, 0, .50), (.05, 0, .50), .24, O.SAGE, 20)).join(K.box(-.30, 0, .20, .5, .34, .20, O.DGREY)).join(K.box(-.28, 0, .78, .26, .22, .12, O.DGREY))
    for k in range(6):
        m.join(K.cyl(.26, .02, O.SAGE, 20).turned("y", 90).at(-.58+k*.11, 0, .50))
    m.join(K.rod((.05, 0, .50), (.18, 0, .50), .06, STEEL, 10)).join(K.rod((.18, 0, .50), (.46, 0, .50), .27, K.CAST, 20)).join(K.box(.32, 0, .20, .2, .4, .20, K.CAST))
    m.join(K.pipe([(.32, 0, .72), (.32, 0, 1.25), (.32, .34, 1.25)], .08, O.RED, 12, .12)).join(K.pipe([(.46, 0, .50), (.66, 0, .50), (.66, .34, .50)], .08, "bare", 12, .10))
    return m.join(K.gauge(.06, 20).at(.32, -.09, 1.0)).join(K.panel(.5, .36, 3).at(-.42, -.30, 1.12)).join(K.box(-.42, -.22, .62, .06, .06, 1.0, O.DGREY))


def sack_truck(seed=3):
    """Two-wheeled truck with a case on it, tipped up on its toe."""
    m = Mesh()
    for s in (-1, 1):
        m.join(K.tube([(s*.18, .04, .05), (s*.18, .04, 1.08), (s*.18, .16, 1.24)], .018, O.RED, 8, .06)).join(K.cyl(.12, .05, O.BLACK, 16).turned("y", 90).at(s*.26-.025, .10, .12))
    for z in (.3, .6, .9):
        m.join(K.rod((-.18, .04, z), (.18, .04, z), .014, O.RED, 6))
    return m.join(K.box(0, -.12, .03, .44, .34, .012, STEEL)).join(K.carton(.46, .32, .36, SLATE, 0, seed).at(0, -.14, .037)).join(K.carton(.40, .30, .28, NET, 0, seed+1).at(.01, -.14, .397))


def bin_(mat=O.SAGE):
    """Pedal bin."""
    return K.lathe([(.15, 0), (.17, .02), (.18, .50), (.19, .52)], mat, 18).join(K.lathe([(.19, .52), (.17, .58), (0, .60)], O.BLACK, 18)).join(K.box(0, -.19, .03, .10, .08, .015, STEEL))


def bag(mat=OLIVE):
    """Duffel bag lying along X with a strap and two handles."""
    m = K.lathe([(.0, -.36), (.13, -.36), (.17, -.32), (.18, 0), (.17, .32), (.13, .36), (0, .36)], mat, 12).moved(np.diag([1, .82, 1, 1])).turned("y", 90).at(0, 0, .16)
    for x in (-.14, .14):
        m.join(K.lathe([(.182, x-.02), (.186, x-.02), (.186, x+.02), (.182, x+.02)], O.BLACK, 12).moved(np.diag([1, .82, 1, 1])).turned("y", 90).at(0, 0, .16))
    return m.join(K.tube([(-.14, -.05, .33), (-.10, -.06, .42), (.10, -.06, .42), (.14, -.05, .33)], .010, O.BLACK, 6, .05))


def footlocker(mat=OLIVE):
    """Steel trunk, 0.8 x 0.42."""
    m = K.box(0, 0, .17, .80, .42, .32, mat).join(K.box(0, 0, .365, .82, .44, .07, mat))
    for x in (-.38, .38):
        for z in (.05, .30):
            m.join(K.box(x, -.212, z, .05, .012, .05, STEEL))
    return m.join(K.box(0, -.222, .32, .07, .02, .11, STEEL)).join(K.box(0, 0, .405, .5, .20, .006, O.DGREY)).join(up("PATIENCE", .05, O.TAG).at(0, -.2125, .15))


def tray(seed=0, full=True):
    """A mess tray as somebody left it: plate, bowl, cup, fork and knife."""
    m = K.box(0, 0, .006, .42, .30, .012, O.SAGE)
    for x, y, a, b in ((0, -.15, .42, .012), (0, .15, .42, .012), (-.21, 0, .012, .30), (.21, 0, .012, .30)):
        m.join(K.box(x, y, .014, a, b, .016, O.SAGE))
    m.join(K.lathe([(.06, .002), (.105, .016), (.102, .019), (.058, .006), (0, .006)], "bare", 12).at(-.06, -.02, .012))
    if full:
        m.join(K.lathe([(.075, .006), (.06, .022), (.03, .030), (0, .032)], pal(("#7A4A2A", "#A9834A", "#6B5A34")[seed % 3], .8), 7).at(-.06, -.02, .013))
    m.join(K.lathe([(.03, 0), (.055, .045), (.051, .045), (.028, .006), (0, .006)], "bare", 10).at(.12, .07, .012)).join(K.cyl(.032, .085, "bare", 10).at(.13, -.07, .012)).join(K.cyl(.028, .002, O.BLACK, 8).at(.13, -.07, .0975))
    for x, w in ((-.185, .010), (.055, .008)):
        m.join(K.quad(0, 0, 0, w, .17, STEEL, -90).at(x, -.02, .018)).join(K.quad(0, 0, 0, .020, .05, STEEL, -90).at(x, .055, .018))
    return m


def condiments():
    """Sauce, salt and pepper in a wire holder."""
    m = K.box(0, 0, .006, .24, .12, .012, STEEL)
    for x, c in ((-.07, O.RED), (.0, pal("#C79A3A", .5))):
        m.join(K.lathe([(.028, .012), (.030, .02), (.030, .13), (.012, .17), (.010, .20), (0, .20)], c, 12).at(x, 0, 0))
    for y, c in ((-.03, PAPER), (.03, O.DGREY)):
        m.join(K.lathe([(.018, .012), (.018, .07), (.012, .085), (0, .088)], c, 10).at(.075, y, 0))
    return m


def helmet(mat=O.TAG):
    """Flying helmet with its visor down, facing -Y, standing on z = 0."""
    m = K.lathe([(.11, 0), (.125, .02), (.135, .12), (.115, .21), (.06, .255), (0, .265)], mat, 16).moved(np.diag([.92, 1.08, 1, 1]))
    v = K.lathe([(.139, .07), (.139, .165)], O.BLACK, 10, arc=150).turned("z", -165).moved(np.diag([.94, 1.10, 1, 1]))
    return m.join(v).join(K.box(0, .02, .20, .035, .25, .13, O.ORANGE))


def papers(seed=0, n=3, away=False):
    """A few sheets, a clipboard and a pen lying on a desk, to be read from -Y, or from +Y if away."""
    m, rng = K.box(0, 0, .004, .23, .32, .008, NET).join(K.box(0, .14, .014, .10, .03, .014, STEEL)), np.random.default_rng(seed)
    def sheet(i):
        return printed("forms", ("ost_watch", "ost_issued", "ost_kit", "ost_manifest", "ost_fines")[(seed+i) % 5], hold="flat", shadow=False).turned("x", -90)
    m.join(sheet(0).at(0, -.01, .0095))
    if away:
        m = m.turned("z", 180)
    for i in range(n):
        m.join(sheet(i+1).turned("z", 180*away).turned("z", float(rng.uniform(-25, 25))).at(.30+i*.04, float(rng.uniform(-.05, .05)), .002+i*.002))
    return m.join(K.rod((.10, -.12, .017), (.16, .0, .017), .005, O.RED, 6))


def stool(h=.46):
    """Round stool on a post, with a ring for the feet."""
    m = K.lathe([(.19, h-.05), (.195, h-.01), (.17, h), (0, h+.004)], HIDE, 16).join(K.lathe([(0, h-.05), (.19, h-.05)], O.DGREY, 16).flipped()).join(K.cyl(.025, h-.05, STEEL, 8))
    m.join(K.lathe([(.17, 0), (.17, .012), (.05, .04), (.025, .05)], STEEL, 16)).join(K.lathe([(.13, .165), (.142, .175), (.13, .185), (.118, .175), (.13, .165)], STEEL, 14))
    return m.join(K.box(0, 0, .175, .25, .014, .014, STEEL)).join(K.box(0, 0, .175, .014, .25, .014, STEEL))


def big(seed):
    """A house plant that has had years to grow, in a pot on the deck."""
    return H.plant(.07, seed, 11).moved(np.diag([2.4, 2.4, 2.7, 1]))


def armchair():
    """Deep chair in worn hide, 0.85 wide, facing +Y."""
    m = K.box(0, 0, .17, .66, .70, .18, HIDE).join(F.pad(.50, .58, .16, HIDE, .05, .02, 0, 2, 3).at(0, .06, .34))
    m.join(F.pad(.54, .17, .62, HIDE, .06, 0, 0, 2, 3).turned("x", 10).at(0, -.30, .62))
    for s in (-1, 1):
        m.join(F.pad(.15, .76, .44, HIDE, .05, 0, 0, 2, 3).at(s*.345, .0, .32))
        for y in (-.30, .30):
            m.join(K.cyl(.025, .10, "wood", 8).at(s*.30, y, 0))
    return m


def low_table(r=.34, h=.45):
    return K.lathe([(r, h-.035), (r, h-.005), (r-.01, h), (0, h)], "wood", 24).join(K.cyl(.035, h-.03, O.DGREY, 10)).join(K.lathe([(.22, 0), (.22, .012), (.05, .04), (0, .04)], O.DGREY, 18)).join(K.cyl(r, .004, "wood", 24).flipped().at(0, 0, h-.037))


def picture(kind, w=.9, h=.6):
    """Framed picture on a wall: a ship over a planet, or a harbour of lights."""
    m = K.box(0, -.008, 0, w, .016, h, pal("#22303C", .7))
    for s in (-1, 1):
        m.join(K.box(0, -.018, s*(h/2+.02), w+.08, .036, .04, "wood")).join(K.box(s*(w/2+.02), -.018, 0, .04, .036, h, "wood"))
    f = lambda r, x, z, mat, y: K.cyl(r, .001, mat, 26).turned("x", 90).at(x, y, z)
    if kind == 0:
        m.join(f(h*.34, w*.22, -h*.08, pal("#B98F5A", .8), -.0165)).join(f(h*.10, -w*.34, h*.30, pal("#C9C6BC", .8), -.0165))
        m.join(K.box(w*.22, -.0185, -h*.08, h*1.1, .001, .012, pal("#D9CBA8", .8)).turned("y", 12))
        m.join(P.slab([(-.20, -.02), (-.16, .025), (.10, .03), (.20, .0), (.10, -.03)], .0, .001, O.TAG).turned("x", 90).at(-w*.14, -.0190, -h*.02)).join(K.box(-w*.16, -.0195, h*.045, .03, .001, .05, O.TAG))
    else:
        m.join(K.box(0, -.0165, -h*.30, w, .001, h*.4, pal("#3A4A44", .8)))
        for i in range(9):
            x, q = -w*.42+i*w*.105, h*(.10+.16*((i*5) % 7)/7)
            m.join(K.box(x, -.0175, -h*.10+q/2, w*.085, .001, q, O.DGREY)).join(K.box(x, -.0182, -h*.10+q*.6, w*.02, .001, .018, "lightwarm"))
    return m


def rack19(seed=1, h=1.9):
    """Cabinet of radio and computing gear, 0.7 wide: units with lamps, handles and grilles."""
    m, z, k = K.box(0, .02, h/2, .70, .62, h, O.DGREY), .10, seed
    while z < h-.16:
        u = (.13, .18, .26, .09)[k % 4]
        m.join(K.box(0, -.296, z+u/2, .62, .012, u-.012, (O.BLACK, O.GREY, O.RIB)[k % 3]))
        if k % 4 == 2:
            for i in range(4):
                m.join(K.box(0, -.305, z+.05+i*.048, .44, .008, .022, O.BLACK if k % 3 else O.DGREY))
        else:
            m.join(K.lamps([("lightgreen", "lightamber", "lightgreen", O.RED)[(i*k) % 4] for i in range(5)], .045, .014).at(-.12, -.304, z+u/2))
        for s in (-1, 1):
            m.join(K.box(s*.285, -.318, z+u/2, .014, .03, u*.6, STEEL))
        z, k = z+u, k+1
    return m


def chart_table(w=1.8, d=1.1):
    """Plotting table: a lit chart under glass, drawers of charts below, dividers and a ruler on top."""
    m = K.box(0, 0, .42, w-.16, d-.16, .72, O.DGREY).join(K.box(0, 0, .83, w, d, .10, O.RIB)).join(K.box(0, 0, .04, w-.24, d-.24, .08, O.BLACK)).join(K.box(0, 0, .882, w-.14, d-.14, .008, pal("#22303C", .5)))
    for k in range(5):
        m.join(K.box(0, -(d-.16)/2-.008, .20+k*.13, w-.26, .016, .115, O.GREY)).join(K.pull(.14, STEEL).at(-.4, -(d-.16)/2-.016, .20+k*.13)).join(K.pull(.14, STEEL).at(.4, -(d-.16)/2-.016, .20+k*.13))
    for r in (.14, .27, .40):
        m.join(K.lathe([(r, .002), (r-.004, .002)], "lightgreen", 28).at(-.25, 0, .887))
    m.join(K.cyl(.05, .003, "lightamber", 16).at(-.25, 0, .887))
    for a, r, c in ((30, .14, O.TAG), (140, .27, O.ORANGE), (255, .40, O.TAG), (310, .27, "lightgreen")):
        m.join(K.cyl(.014, .004, c, 10).at(-.25+r*math.cos(math.radians(a)), r*math.sin(math.radians(a)), .887))
    m.join(K.box(.45, .20, .889, .42, .045, .005, STEEL).turned("z", 0)).join(papers(4, 1).turned("z", 12).at(.50, -.18, .886)).join(K.mug("#5F7F86").at(.78, .40, .88))
    return m


def frames(dk, side, line, a0, a1, step, z, first):
    """Frame numbers stencilled along a passage."""
    for i, a in enumerate(np.arange(a0, a1, step)):
        dk.on_wall(side, line, a, z, up(f"FR {first+i*2}", .085, O.BLACK).at(0, -.016, 0))


def furnish(ship, dk, put, wreck):
    ins = ship.inside
    hangar(ship, dk, put, wreck)
    lower(ship, dk, put, wreck)
    middle(ship, dk, put, wreck)
    upper(ship, dk, put, wreck)
    stains(ins, wreck)


def stains(ins, wreck):
    """Where oil dripped and wheels turned: flat marks a hair above the deck."""
    if not fine():
        return
    rng, oil = np.random.default_rng(11), pal("#1F2123", .62)
    for x0, x1, y0, y1, n in ((-37, -11, -50, -12, 9), (11, 37, -50, -12, 9), (-28, -7, -70, -58, 5), (7, 24, -70, -58, 4)):
        for _ in range(n):
            r, x, y = float(rng.uniform(.18, .55)), float(rng.uniform(x0, x1)), float(rng.uniform(y0, y1))
            a = np.linspace(0, 2*math.pi, 13)[:-1]
            q = r*rng.uniform(.72, 1.1, 12)
            ins.add([(x+q[i]*math.cos(a[i]), y+q[i]*.8*math.sin(a[i]), D5+.004) for i in range(12)], [tuple(range(12))], oil)
    for s in (-1, 1):                                            # the tug's tracks, turning in to each parking box
        for y in (-40.5, -19.0):
            for e in (-.6, .6):
                p = [(s*(7.6+14*t), y+2.6*t*t+e, D5+.005) for t in np.linspace(0, 1, 9)]
                for (ax, ay, z), (bx, by, _) in zip(p, p[1:]):
                    v = [(ax, ay-.07, z), (bx, by-.07, z), (bx, by+.07, z), (ax, ay+.07, z)]
                    ins.add(v if s > 0 else v[::-1], [(0, 1, 2, 3)], oil)


def hangar(ship, dk, put, wreck):
    ins = ship.inside
    for s, y, t in ((1, -51, "1"), (1, -29.5, "2"), (-1, -51, "3"), (-1, -29.5, "4")):    # the number of each parking box
        if fine() and not (wreck and s < 0 and y < -40):
            ins.join(words(t, 2.2, O.TAG).turned("z", 90*s).at(s*12.6, y+2.4, D5+.008))
    for i, (x, y, t, h, net) in enumerate(((-31.6, -54.6, 0, 1.5, True), (-24.4, -54.6, 0, 1.3, True), (12.9, -54.6, 0, 1.4, True), (33.3, -54.6, 0, 1.2, False),
                                           (-17.4, -7.0, 180, 1.3, True), (22.2, -7.0, 180, 1.5, True), (-31.0, -7.1, 180, 1.1, True))):
        put(stack(i+1, h=h, net=net), x, y, D5, (1.2, 1.0, h+.2), t+(-4, 3, 0, 5)[i % 4])
    put(drums((O.RED, "sage", SLATE), "CUTTING OIL"), 15.9, -6.75, D5, (2.0, .74, 1.0), 180)
    put(drums((SLATE, SLATE), "COOLANT"), -14.9, -54.9, D5, (1.4, .74, 1.0), 0)
    put(rocket(), 7.9, -38.6, D5, (2.9, 1.1, 1.5), 90)
    put(steps(2.2), -8.3, -41.5, D5, (1.0, 2.9, 1.1), 0)
    put(footlocker(), 11.0, -6.6, D5, (.82, .44, .42), 180)
    dk.on_wall("y-", -56, -11.0, D5+2.2, notice(("NO HOT WORK", "WHILE SHIPS ARE FUELLING"), 1.9, .62, O.YELLOW, O.BLACK, .105))
    dk.on_wall("y-", -56, 7.3, D5+2.5, notice(("RAMP CREW ONLY", "WATCH THE EDGE"), 1.7, .62, O.YELLOW, O.BLACK, .105))
    dk.on_wall("y+", -6, 8.55, D5+2.6, sheets(1.2, .9, 3))


def lower(ship, dk, put, wreck):
    ins = ship.inside
    # fuel dock
    for i, x in enumerate((-27, -23.4, -16.6, -13)):
        if fine():
            ins.join(words(str(i+1), .6, O.YELLOW).at(x-.8, -61.9, D5+.008))
    put(pump(), -14.6, -56.75, D5, (1.5, .8, 1.3), 0)
    put(drums((O.RED, O.RED), "FUEL SAMPLES"), -11.9, -56.65, D5, (1.4, .74, 1.0), 0)
    put(K.cart(), -9.2, -62.8, D5, (1.1, .6, .9), 75)
    put(stack(21, h=1.0), -28.6, -60.2, D5, (1.2, 1.0, 1.2), 90)
    dk.on_wall("x-", -30, -65.2, D5+1.5, K.reel(.40))
    dk.on_wall("x-", -30, -68.4, D5+1.9, notice(("FUEL", "NO NAKED FLAME", "EARTH EVERY TANK"), 1.5, .74, O.YELLOW, O.BLACK, .10))
    dk.keep(-29.8, -65.2, D5+1.4, .8)
    dk.keep(-29.8, -68.4, D5+1.9, .9)
    dk.on_wall("x+", -5, -64.0, D5+1.65, sheets(1.2, .8, 5))
    dk.keep(-5.2, -64.0, D5+1.65, .8)
    ins.join(K.duct(24.6, .6, .36, O.GREY).turned("z", -90).at(-29.8, -59.4, D5+3.28))
    for x in np.arange(-28, -6, 4.0):                            # its hangers and the grilles it blows through
        ins.join(P.box(.05, .70, .03, STEEL, 0, (x, -59.4, D5+2.905))).join(K.vent(.5, .24).turned("x", 90).at(x+1.6, -59.4, D5+2.915))
    # magazine
    for i, (x, h) in enumerate(((11.6, .9), (13.1, 1.2), (19.6, 1.2), (21.1, .8))):
        put(stack(31+i, h=h, net=i % 2 == 0), x, -70.55, D5, (1.2, 1.0, h+.2), 180)
    if fine():
        for i, x in enumerate((10, 13, 19, 22)):
            ins.join(words("ABCD"[i], .5, O.YELLOW).at(x, -62.9, D5+.008))
    put(K.cart(), 17.9, -57.4, D5, (1.1, .6, .9), 0)
    put(footlocker(O.DGREY), 20.4, -56.45, D5, (.82, .44, .42), 0)
    dk.on_wall("x-", 5, -63.0, D5+1.9, notice(("LIVE WEAPONS", "TWO PEOPLE ON EVERY LIFT"), 1.9, .60, O.YELLOW, O.BLACK, .095))
    dk.keep(5.2, -63.0, D5+1.9, 1.1)
    dk.on_wall("x-", 5, -66.0, D5+1.6, sheets(1.2, .8, 7))
    dk.keep(5.2, -66.0, D5+1.6, .8)
    # engine control
    put(K.table(1.5, .7, .76), -3.5, -71.45, D5, (1.5, .7, .8), 180)
    ins.join(papers(1, away=True).at(-3.9, -71.45, D5+.76)).join(K.mug().at(-3.05, -71.3, D5+.76)).join(K.desk_lamp().turned("z", 200).at(-2.95, -71.62, D5+.76)).join(K.book().turned("z", 80).at(-3.45, -71.62, D5+.765))
    put(stool(), -3.4, -70.75, D5, (.36, .36, .46))
    dk.on_wall("y-", -72, -3.4, D5+1.75, sheets(1.6, .8, 9))
    dk.keep(-3.4, -71.8, D5+1.75, 1.0)
    put(K.shelf(1.5, 2.0, .36, 5, 23, "sheets"), 3.5, -66.28, D5, (1.5, .36, 2.0), 0)
    dk.on_wall("x+", 4.7, -69.0, D5+1.85, mimic())
    dk.keep(4.5, -69.0, D5+1.8, 1.2)
    # engine deck: the corner behind each side wall
    put(K.workbench(2.4), -7.6, -72.78, D5, (2.4, .8, .95), 0)
    dk.keep(-7.6, -72.5, D5+1.4, 1.5)
    put(drums((SLATE, O.RED, SLATE), "GREASE AND OIL"), 7.4, -72.78, D5, (2.0, .74, 1.0), 0)
    put(stack(41, h=1.3), 8.2, -105.1, D5, (1.2, 1.0, 1.5), 180)
    put(stack(42, h=.9, net=False), 9.8, -105.1, D5, (1.2, 1.0, 1.1), 180)
    put(K.cart(), -7.4, -99.5, D5, (1.1, .6, .9), 20)
    # the long passage to the port lock: rails to hold, pipes low down, and where you are
    for side, x in (("x-", -36), ("x+", -33)):
        s = -1 if side == "x-" else 1
        for y0 in (-4.6, 1.2, 7.0, 12.8):
            dk.on_wall(side, x, y0+1.9, D5+1.0, K.grab(3.4, stand=.15))
        frames(dk, side, x, -4.2, 17, 4.15, D5+1.32, 41 if s < 0 else 42)
        for z, r, m in ((.26, .05, "bare"), (.42, .035, O.RED)):
            ins.join(K.rod((x-s*.20, -5.88, D5+z), (x-s*.20, 17.88, D5+z), r, m, 8))
            for e in (-5.90, 17.90):
                ins.join(P.box(r*2+.07, .03, r*2+.07, STEEL, 0, (x-s*.20, e, D5+z)))
        for y in np.arange(-4.8, 17.5, 2.9):
            ins.join(P.box(.20, .05, .34, STEEL, 0, (x-s*.15, y, D5+.34)))
    dk.on_wall("x-", -36, 2.4, D5+1.42, arrow("PORT LOCK", 1))
    dk.on_wall("x+", -33, 9.6, D5+1.42, arrow("HANGAR", 1))
    # port lock
    dk.on_wall("x+", -33, 20.9, D5+1.55, K.panel(.7, .55, 4))
    dk.keep(-33.2, 20.9, D5+1.5, .7)
    dk.on_wall("y+", 22, -34.9, D5+1.8, notice(("CHECK YOUR SUIT", "SEALS  AIR  TETHER", "THEN OPEN THE LOCK"), 1.5, .74, O.YELLOW, O.BLACK, .10))
    dk.keep(-34.9, 21.8, D5+1.8, .9)
    for i, x in enumerate((-39.4, -38.5, -37.1)):
        ins.join(helmet((O.TAG, O.ORANGE, O.TAG)[i]).turned("z", (8, -14, 4)[i]).at(x, 21.66, D5+2.026))
    put(footlocker(O.DGREY), -35.5, 18.35, D5, (.82, .44, .42), 180)
    ins.join(bag().turned("z", 5).at(-37.75, 18.36, D5+.47))
    # foot of the stair
    put(K.lockers(1.8, 2.0, .42, 3, 2), -2.5, -56.34, D5, (1.8, .42, 2.0), 0)
    put(sack_truck(), 4.5, -62.9, D5, (.6, .5, 1.2), -90)
    lines(ins, D5, ((-.9, -65.8, -.9, -56.2), (.9, -65.8, .9, -56.2)))


def lines(ins, z, legs):
    """Yellow lines that keep a way through clear."""
    for x0, y0, x1, y1 in legs:
        ins.join(P.box(max(.08, abs(x1-x0)), max(.08, abs(y1-y0)), .008, O.YELLOW, 0, ((x0+x1)/2, (y0+y1)/2, z+.004)))


def arrow(text, way):
    """Which way to go."""
    m = K.box(0, -.01, 0, 1.3, .02, .22, O.DGREY).join(K.screws(K.corners(1.3, .22, -.02, .025))).join(up(text, .09).at(-way*.12, -.0235, -.045))
    return m.join(P.slab([(-.10, -.02), (.02, -.02), (.02, -.06), (.10, 0), (.02, .06), (.02, .02), (-.10, .02)], .0, .004, O.YELLOW).turned("x", 90).turned("y", 0 if way > 0 else 180).at(way*.50, -.0235, 0))


def mimic():
    """The plant drawn on a wall: reactor, drive, coolers and engines joined by lit lines."""
    m = K.box(0, -.03, 0, 1.9, .06, .80, O.DGREY).join(K.box(0, -.063, 0, 1.82, .006, .72, pal("#22303C", .5))).join(K.screws(K.corners(1.9, .80, -.06, .02)))
    at = {"REACTOR": (-.55, .10), "DRIVE": (.0, .10), "ENGINES": (.60, .10), "COOLER": (-.55, -.22), "SHIELD": (.0, -.22), "TANKS": (.60, -.22)}
    for a, b in ((-.55, .0), (.0, .60)):
        m.join(K.box((a+b)/2, -.068, .12, b-a, .004, .012, "lightgreen")).join(K.box((a+b)/2, -.068, -.20, b-a, .004, .010, O.YELLOW))
    for x in (-.55, 0, .60):
        m.join(K.box(x, -.068, -.04, .010, .004, .32, "lightamber" if x == .60 else "lightgreen"))
    for i, (t, (x, z)) in enumerate(at.items()):
        m.join(K.box(x, -.071, z+.02, .34, .010, .15, O.GREY)).join(up(t, .048, O.BLACK).at(x, -.0775, z+.012)).join(K.box(x+.13, -.079, z-.03, .03, .008, .018, "lightamber" if t == "SHIELD" else "lightgreen"))
    return m.join(up("MAIN PLANT", .06, O.TAG).at(0, -.0675, .27))


def middle(ship, dk, put, wreck):
    ins = ship.inside
    # the landing of each deck
    for z, k in ((D4, 2), (D3, 4), (D2, 6)):
        dk.on_wall("y+", -56, -2.4, z+1.65, sheets(1.5, .9, k))
        dk.keep(-2.4, -56.2, z+1.65, 1.0)
        lines(ins, z, ((-1.5, -65.8, -1.5, -62.2), (1.6, -62.9, 1.6, -56.2)))
    for z in (D4, D2):
        ins.join(big(5 if z == D4 else 8).at(-4.55, -65.45, z))
    put(bin_(), -4.55, -56.5, D3, (.38, .38, .6))
    # ready room
    z = D4
    put(lectern(), -15.55, -63.7, z, (.6, .5, 1.15), -90)
    dk.on_wall("x+", -5, -63.4, z+1.84, chart())
    dk.keep(-5.2, -63.4, z+1.7, 1.2)
    put(K.table(1.8, .6, .74), -12.0, -56.5, z, (1.8, .6, .78), 0)
    ins.join(urn().at(-12.55, -56.45, z+.74))
    for i in range(4):
        ins.join(K.mug(("#C9C4B4", "#4F6B53", "#5F7F86", "#C9C4B4")[i]).turned("z", i*70).at(-12.15+i*.15, -56.5+(i % 2)*.12, z+.74))
    ins.join(papers(6, 1).at(-11.45, -56.5, z+.74))
    put(K.bench(2.2), -13.2, -65.15, z, (2.2, .36, .46), 180)
    ins.join(bag(SLATE).turned("z", -6).at(-12.6, -65.15, z+.47))
    for i, x in enumerate((-8.4, -7.7, -6.6)):
        ins.join(helmet((O.TAG, O.ORANGE, O.TAG)[i]).turned("z", 180+(10, -8, 22)[i]).at(x, -65.6, z+1.526))
    ins.join(K.soft(.36, .30, .05, OLIVE, .03).turned("z", 20).at(-10.8, -64.0, z+.515)).join(K.book(cover=pal("#3A4A5A", .7)).turned("z", 70).at(-14.6, -62.3, z+.52))
    # flight control
    dk.on_wall("x-", 5, -62.6, z+1.88, board_of_ships())
    dk.keep(5.2, -62.6, z+1.7, 1.3)
    for x, y in ((9.5, -61.2), (12.5, -63.5)):
        put(stool(.60), x, y, z, (.36, .36, .6))
    put(K.lockers(1.6, 1.1, .5, 2, 4), 8.0, -65.2, z, (1.6, .5, 1.1), 180)
    ins.join(papers(8).turned("z", 180).at(8.2, -65.2, z+1.126)).join(H.plant(.09, 4, 10).at(7.45, -65.2, z+1.126))
    put(rack19(2, 1.5), 5.5, -64.9, z, (.7, .64, 1.5), 90)
    put(bin_(O.DGREY), 15.8, -58.2, z, (.38, .38, .6))
    # galley
    z = D3
    for s in (-1, 1):
        for i in range(0, 5):
            if i in (1, 3) or not wreck:
                ins.join(tray(i+s, i % 2 == 0).turned("z", 90*s+(i*7-12)).at(-12.4+s*.30, -66+i*1.7, z+.79))
    put(K.table(5.0, 1.1, .79, "wood", 3), -8.7, -63.2, z, (5.0, 1.1, .8), 90)
    for s in (-1, 1):
        put(K.bench(4.8), -8.7+s*.95, -63.2, z, (4.8, .36, .46), 90)
    ins.join(condiments().turned("z", 60).at(-12.4, -62.9, z+.79)).join(condiments().turned("z", 20).at(-8.65, -63.6, z+.79)).join(tray(2).turned("z", 84).at(-8.4, -61.9, z+.79)).join(K.mug().at(-8.95, -62.2, z+.79))
    for i in range(6):                                           # clean trays stacked at the end of the counter
        ins.join(K.box(0, 0, 0, .42, .30, .014, O.SAGE).turned("z", (i*5) % 4-1.5).at(-13.55, -69.5, z+.935+i*.018))
    for i in range(7):
        ins.join(K.plate(.12).at(-13.05, -69.55, z+.925+i*.011))
    put(bin_(), -9.6, -69.6, z, (.38, .38, .6), 180)
    put(stack(51, 1.0, .8, .9, False), -16.1, -57.0, z, (1.0, .8, 1.1), 0)
    # stores
    for i, (x, y, h) in enumerate(((6.1, -61.6, 1.3), (6.1, -64.4, .9), (6.1, -68.9, 1.4))):
        put(stack(61+i, h=h, net=i != 1), x, y, z, (1.2, 1.0, h+.2), 90)
    put(sack_truck(9), 11.9, -69.3, z, (.6, .5, 1.2), 180)
    put(K.table(1.2, .6, .78), 7.0, -56.5, z, (1.2, .6, .8), 0)
    ins.join(K.carton(.42, .34, .30, NET, 0, 9).at(7.2, -56.45, z+.78)).join(papers(3, 2).at(6.6, -56.5, z+.78))
    dk.on_wall("y+", -56, 9.4, z+1.65, notice(("STORES", "SIGN FOR WHAT YOU TAKE"), 1.4, .46, O.DGREY, O.TAG, .075))
    dk.keep(9.4, -56.2, z+1.65, .9)
    # bunks
    z = D2
    for row, y in enumerate((-59.45, -68.65)):
        for i in range(4):
            x = -18.35+i*3.1
            put(footlocker((OLIVE, O.DGREY, SLATE)[(i+row) % 3]), x-.25, y, z, (.82, .44, .42), 180 if row == 0 else 0)
            if (i+row) % 2:
                ins.join(bag((SLATE, OLIVE)[row]).turned("z", 8-16*row).at(x-.22, y, z+.41))
            else:
                ins.join(K.soft(.40, .30, .09, (K.BLANKET, K.SHEET)[i % 2], .03).at(x-.22, y, z+.408))
    dk.on_wall("y+", -56, -13.5, z+1.65, sheets(1.8, .9, 11))
    dk.keep(-13.5, -56.2, z+1.65, 1.2)
    dk.on_wall("x+", -5, -64.0, z+1.8, notice(("QUIET", "HALF THE SHIP IS ASLEEP"), 1.5, .46, O.DGREY, O.TAG, .075))
    dk.keep(-5.2, -64, z+1.8, .9)
    put(laundry(), -5.55, -66.3, z, (.7, .9, .9))
    # sick bay
    put(stool(.5), 9.95, -63.4, z, (.36, .36, .5))
    put(bin_(O.TAG), 10.75, -56.5, z, (.38, .38, .6))
    put(K.shelf(1.5, 1.9, .42, 4, 77), 5.34, -64.9, z, (1.5, .42, 1.9), 90)
    put(oxygen(), 6.7, -65.6, z, (.7, .36, 1.3), 180)
    dk.on_wall("x-", 5, -61.9, z+1.65, eye_chart())
    dk.keep(5.2, -61.9, z+1.65, .6)
    dk.on_wall("x-", 5, -60.9, z+1.65, bones())
    dk.keep(5.2, -60.9, z+1.65, .6)
    # washroom
    for x in (-4.1, -3.3, -2.5):
        put(K.basin(), x, -66.335, z, (.6, .4, .9), 0)
    dk.on_wall("y+", -66, -1.35, z+1.35, dryer())
    put(bin_(O.TAG), -1.35, -66.45, z, (.38, .38, .6))
    put(mop(), 4.4, -66.7, z, (.5, .4, .9), 0)
    dk.on_wall("x-", -5, -66.75, z+1.7, notice(("WATER IS MADE HERE", "THREE MINUTES EACH"), .8, .34, O.DGREY, O.TAG, .042))


def lectern():
    """Stand for whoever gives the briefing, facing -Y, with a sloping top and the day's orders."""
    m = K.box(0, 0, .02, .56, .46, .04, O.DGREY).join(K.box(0, .02, .53, .40, .30, 1.0, O.RIB)).join(K.box(0, -.132, .62, .30, .006, .34, O.DGREY)).join(up("PATIENCE", .05, O.TAG).at(0, -.1365, .60))
    top = K.box(0, 0, 0, .58, .46, .03, "wood").join(K.box(0, .215, .025, .58, .02, .03, "wood")).join(K.box(-.10, 0, .018, .21, .29, .004, PAPER)).join(K.box(.14, 0, .018, .21, .29, .004, PAPER))
    for i in range(6):
        top.join(K.box(-.10+(i % 2)*.24, .08-(i//2)*.05, .021, .15, .006, .001, O.DGREY))
    return m.join(top.turned("x", -18).at(0, .0, 1.06)).join(K.tube([(.24, -.10, 1.10), (.24, -.10, 1.28), (.20, .06, 1.36)], .007, O.BLACK, 6, .04)).join(K.cyl(.018, .05, O.BLACK, 10).turned("x", 60).at(.20, .05, 1.35))


def chart():
    """The sky round Ondra, for the briefing: rings, moons and two pencilled courses."""
    m = K.box(0, -.01, 0, 2.0, .02, 1.25, pal("#22303C", .7))
    for s in (-1, 1):
        m.join(K.box(0, -.014, s*.64, 2.06, .028, .03, STEEL)).join(K.box(s*1.015, -.014, 0, .03, .028, 1.25, STEEL))
    flat = lambda q, x, z, y: q.turned("x", 90).at(x, y, z)
    for r in (.22, .36, .50):
        m.join(flat(K.lathe([(r, .001), (r-.004, .001)], K.CREAM, 28), -.30, -.03, -.021))
    m.join(flat(K.cyl(.13, .002, pal("#B98F5A", .8), 24), -.30, -.03, -.021))
    for a, r, t in ((40, .22, "ORU"), (160, .36, "SILL"), (-50, .50, "HALE")):
        x, q = -.30+r*math.cos(math.radians(a)), -.03+r*math.sin(math.radians(a))
        m.join(flat(K.cyl(.028, .003, O.TAG, 14), x, q, -.021)).join(up(t, .045, O.TAG).at(x+.10, -.0225, q+.02))
    for pts, c in (([(.14, .11), (.45, .30), (.80, .22)], O.ORANGE), ([(.02, -.41), (.40, -.35), (.80, .10)], O.YELLOW)):
        for (a, b), (c0, d) in zip(pts, pts[1:]):
            m.join(K.rod((a, -.023, b), (c0, -.023, d), .004, c, 4))
    return m.join(up("ONDRA AND HER MOONS", .065, O.TAG).at(.0, -.0225, .52)).join(up("PATROL", .05, O.ORANGE).at(.80, -.0225, .28))


def urn():
    """Coffee urn with a tap."""
    return K.lathe([(.13, 0), (.14, .02), (.14, .34), (.12, .38), (.04, .41), (0, .41)], "bare", 20).join(K.cyl(.02, .03, O.BLACK, 8).at(0, 0, .41)).join(K.rod((0, -.14, .07), (0, -.19, .07), .012, STEEL, 8)).join(K.box(0, -.185, .095, .012, .03, .04, O.BLACK)).join(K.lathe([(.145, .30), (.147, .30), (.147, .32), (.145, .32)], O.BLACK, 20))


def board_of_ships():
    """Who is out, who is home, and how much fuel they have: wax pencil on a painted board."""
    m = K.box(0, -.012, 0, 2.1, .024, 1.3, pal("#22303C", .5)).join(K.screws(K.corners(2.1, 1.3, -.024, .03)))
    for s in (-1, 1):
        m.join(K.box(0, -.018, s*.66, 2.16, .036, .03, O.RIB)).join(K.box(s*1.065, -.018, 0, .03, .036, 1.35, O.RIB))
    for i in range(6):
        m.join(K.box(0, -.0255, .36-i*.17, 2.0, .002, .006, O.RIB))
    for x in (-.38, .28):
        m.join(K.box(x, -.0255, -.07, .006, .002, 1.02, O.RIB))
    for t, x in (("SHIP", -.72), ("WHERE", -.05), ("FUEL", .66)):
        m.join(up(t, .065, O.YELLOW).at(x, -.0265, .44))
    for i, (a, b, c) in enumerate((("STOAT 1", "PATROL", "80"), ("STOAT 2", "HOME", "100"), ("STOAT 3", "HOME", "45"), ("TUG", "RINGS", "60"), ("MASTIFF", "DUE 1400", "30"))):
        for t, x, k in ((a, -.72, O.TAG), (b, -.05, O.ORANGE if b != "HOME" else O.TAG), (c, .66, O.TAG)):
            m.join(up(t, .062, k).at(x, -.0265, .245-i*.17))
    return m


def laundry():
    """Canvas bag in a frame on castors."""
    m = K.soft(.56, .76, .62, K.CLOTH, .05, -.10).at(0, 0, .16)
    for s in (-1, 1):
        for q in (-1, 1):
            m.join(K.rod((s*.31, q*.41, .05), (s*.31, q*.41, .84), .014, STEEL, 6)).join(K.cyl(.035, .025, O.BLACK, 10).turned("x", 90).at(s*.31, q*.41+.012, .035))
        m.join(K.rod((s*.31, -.41, .84), (s*.31, .41, .84), .014, STEEL, 6)).join(K.rod((-.31, s*.41, .84), (.31, s*.41, .84), .014, STEEL, 6)).join(K.rod((s*.31, -.41, .14), (s*.31, .41, .14), .012, STEEL, 6))
    return m.join(K.soft(.40, .46, .12, K.SHEET, .05, .03).turned("z", 20).at(.02, .05, .74)).join(K.soft(.30, .26, .10, OLIVE, .05, .03).turned("z", -30).at(-.08, -.18, .76))


def oxygen():
    """Two bottles of oxygen strapped to a stand, with a regulator."""
    m = K.box(0, 0, .03, .66, .34, .06, O.DGREY).join(K.box(0, .15, .62, .60, .03, 1.16, O.DGREY))
    for s in (-1, 1):
        m.join(K.lathe([(.11, .06), (.115, .08), (.115, .98), (.07, 1.08), (.03, 1.10), (.03, 1.16), (0, 1.16)], O.TAG if s < 0 else pal("#2F7A55", .6), 16).at(s*.15, 0, 0)).join(K.cyl(.035, .03, STEEL, 10).at(s*.15, 0, 1.16))
        m.join(K.gauge(.035, 20*s).at(s*.15, -.05, 1.12))
    for z in (.35, .80):
        m.join(K.box(0, -.117, z, .62, .008, .05, O.BLACK)).join(K.box(-.305, .015, z, .01, .26, .05, O.BLACK)).join(K.box(.305, .015, z, .01, .26, .05, O.BLACK))
    return m


def eye_chart():
    m = K.box(0, -.004, 0, .46, .008, .78, O.BLACK).join(K.box(0, -.008, 0, .42, .016, .74, PAPER)).join(K.screws(K.corners(.42, .74, -.016, .02)))
    for t, h, z in (("E", .15, .18), ("F P", .09, .05), ("T O Z", .062, -.06), ("L P E D", .045, -.15), ("P E C F D", .032, -.22), ("E D F C Z P", .022, -.275)):
        m.join(up(t, h, O.BLACK).at(0, -.0175, z))
    return m


def bones():
    """Poster of a person's bones, drawn as plain shapes."""
    m, ink = K.box(0, -.006, 0, .56, .012, .90, pal("#22303C", .7)), K.CREAM
    for s in (-1, 1):
        m.join(K.box(0, -.010, s*.455, .60, .020, .02, "wood"))
        for a, b in (((.11, .22), (.19, .02)), ((.19, .0), (.21, -.17)), ((.06, -.05), (.08, -.23)), ((.08, -.25), (.07, -.40))):
            m.join(K.rod((s*a[0], -.016, a[1]), (s*b[0], -.016, b[1]), .011, ink, 6))
    for i in range(5):
        m.join(K.box(0, -.0165, .21-i*.040, .19-i*.012, .006, .016, ink))
    m.join(K.rod((0, -.016, .28), (0, -.016, -.02), .010, ink, 6)).join(K.cyl(.055, .006, ink, 14).turned("x", 90).at(0, -.012, .33)).join(K.box(0, -.016, .275, .05, .006, .03, ink))
    return m.join(K.box(0, -.016, -.03, .15, .006, .05, ink))


def dryer():
    """Hand dryer: a steel case with a nozzle and a round button."""
    return K.box(0, -.08, 0, .28, .16, .24, "bare").join(K.box(0, -.10, -.13, .10, .08, .03, O.BLACK)).join(K.disc(.03, .02, STEEL, 14).at(0, -.16, .02)).join(K.screws(K.corners(.28, .24, -.16, .02)))


def mop():
    """Bucket on castors with a mop standing in it against the wall."""
    m = K.lathe([(.13, .05), (.17, .34), (.18, .34), (.18, .36), (.16, .36), (.125, .08), (0, .08)], O.YELLOW, 16).join(K.rod((.03, 0, .12), (.10, .20, 1.45), .012, "wood", 8))
    for a in (45, 135, 225, 315):
        m.join(K.cyl(.025, .02, O.BLACK, 8).turned("x", 90).at(.12*math.cos(math.radians(a)), .12*math.sin(math.radians(a))+.01, .026))
    return m.join(K.soft(.16, .14, .12, K.SHEET, .04, .02).at(.03, 0, .28)).join(K.box(-.06, 0, .38, .14, .18, .05, O.DGREY))


def upper(ship, dk, put, wreck):
    ins, z = ship.inside, CAP
    # tower landing
    dk.on_wall("y-", -66, 1.35, z+1.55, H.coat(OLIVE, .9).at(0, -.05, 0).join(K.box(0, -.012, .03, .6, .024, .10, "wood")).join(H.peg().at(0, -.024, .03)).join(H.peg().at(-.2, -.024, .03)).join(H.peg().at(.2, -.024, .03)))
    dk.keep(1.35, -65.8, z+1.4, .5)
    ins.join(big(6).at(-.75, -60.45, z))
    # captain's cabin
    for x, t in ((-6.15, -28), (-4.45, 30)):
        put(armchair(), x, -62.2, z+.020, (.86, .80, .9), t)
    put(low_table(), -5.3, -61.75, z+.020, (.68, .68, .45))
    ins.join(K.mug("#5F7F86").at(-5.15, -61.65, z+.47)).join(K.book(cover=pal("#3A4A5A", .7)).turned("z", 35).at(-5.42, -61.8, z+.47))
    put(footlocker(NET), -8.0, -63.2, z, (.82, .44, .42), 0)
    ins.join(big(9).at(-5.65, -65.45, z))
    dk.on_wall("y-", -66, -6.5, z+1.65, picture(0))
    dk.keep(-6.5, -65.8, z+1.65, .7)
    dk.on_wall("x+", -2, -59.1, z+1.65, picture(1, .8, .55))
    dk.keep(-2.2, -59.1, z+1.65, .7)
    put(K.table(1.1, .5, .74, "wood"), -2.4, -58.0, z, (1.1, .5, .76), -90)
    for x, c in ((-.3, "#8B3A2C"), (-.18, "#4F6B53")):
        ins.join(K.lathe([(.04, 0), (.045, .02), (.045, .16), (.016, .22), (.014, .28), (0, .28)], pal(c, .25), 14).at(-2.35, -58.0+x, z+.74))
    ins.join(K.box(-2.4, -57.75, z+.79, .30, .36, .10, "wood")).join(K.box(-2.4, -57.75, z+.846, .26, .32, .012, O.BLACK))
    # bridge
    z = BRIDGE
    put(chart_table(), -3.95, -60.3, z, (1.8, 1.1, .9), 90)
    put(rack19(1), 5.6, -65.2, z, (.7, .64, 1.9), 180)
    put(rack19(3), 6.35, -65.2, z, (.7, .64, 1.9), 180)
    put(rack19(6), 7.1, -65.2, z, (.7, .64, 1.9), 180)
    dk.on_wall("y-", -66, .6, z+1.34, K.box(0, -.012, 0, 1.9, .024, .30, "wood").join(up("PATIENCE", .17, PAPER).at(0, -.027, 0)).join(K.screws(K.corners(1.9, .32, -.024, .03))))
    dk.keep(.6, -65.8, z+1.4, 1.2)
    for s in (-1, 1):                                            # rubber mats where the watch stands, by the side windows
        ins.join(P.box(.9, 5.4, .012, O.BLACK, 0, (s*7.7, -54.2, z+.006)))
    put(bin_(O.DGREY), 7.9, -58.0, z, (.38, .38, .6))
