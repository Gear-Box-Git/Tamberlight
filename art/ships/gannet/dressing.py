"""Furniture and signs that fill the Gannet's big rooms. Called once, at full detail, after the decks are built.
The middle 1.8 m of every room stays clear for a bed on wheels."""
import math
import numpy as np
from shipkit import fine
from shipkit.mats import BLACK, BRASS, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from shipkit.print import printed
from wren import dray as D
from wren.dray import P
from .build import CLOTH, LIT, MED, PANEL, TEAL, castor, stretcher

F1, F2, F3, F4, F5 = -10.9, -7.6, -4.3, -1.0, 2.3


def paper(name, x, z, y, tilt=0, scale=1.15):
    """One of the Gannet's printed sheets, lying flat on a board whose face is at y."""
    return printed("gannet", name, hold="flat", scale=scale).turned("y", tilt).turned("z", 180).at(x, y, z)


def furnish(ship, k):
    signs(k)
    halls(k)
    triage(k)
    suits(k)
    docks(k)
    operations(ship, k)


# ---------------------------------------------------------------- things
def chairs(n=4):
    """Row of waiting chairs along X on one beam, backs at y = 0."""
    w = n*.56
    m = P.box(w-.1, .06, .05, STEEL, .008, (0, .30, .350))
    for e in (-1, 1):
        m.join(P.box(.05, .50, .03, STEEL, .008, (e*(w/2-.3), .3, .02))).join(P.box(.05, .05, .32, STEEL, 0, (e*(w/2-.3), .3, .18)))
        for y in (.08, .52):
            m.join(P.cyl(.022, .012, "rubber", 8).at(e*(w/2-.3), y, 0))
    for j in range(n):
        x = -w/2+.56*(j+.5)
        m.join(P.box(.48, .45, .07, D.BLUE, .026).at(x, .32, .425)).join(P.box(.48, .06, .42, D.BLUE, .022).turned("x", 8).at(x, .06, .72))
        for e in (-.15, .15):
            m.join(P.tube([(x+e, .34, .381), (x+e, .10, .381), (x+e, .045, .44), (x+e, .015, .74)], .011, STEEL, 6))
    return m


def drip():
    """Drip stand on five castors: telescopic pole, hooks, two bags with lines, a pump clamped on."""
    m = P.cyl(.014, 1.0, STEEL, 8).at(z=.10).join(P.cyl(.010, .92, STEEL, 8).at(z=1.08)).join(P.cyl(.022, .05, BLACK, 8).at(z=1.06)).join(P.cyl(.04, .05, DARK, 10).at(z=.085))
    for j in range(5):
        a = j*2*math.pi/5
        c, s = math.cos(a), math.sin(a)
        m.join(P.rod((0, 0, .115), (.27*c, .27*s, .085), .013, STEEL, 6)).join(P.lathe([(.028, -.012), (.028, .012)], "rubber", 8, True, True).turned("y", 90).at(.27*c, .27*s, .028)).join(P.box(.012, .03, .05, STEEL, 0, (.27*c, .27*s, .06)))
    m.join(P.tube([(-.14, 0, 1.94), (-.12, 0, 1.99), (.12, 0, 1.99), (.14, 0, 1.94)], .006, STEEL, 6))
    for x, c in ((-.14, pal("#D9E4E4", .3)), (.14, pal("#C9A24A", .3))):
        m.join(D.pad(.11, .035, .19, c, .016).at(x, 0, 1.83)).join(P.cyl(.010, .05, WHITE, 6).at(x, 0, 1.69))
        m.join(P.tube([(x, 0, 1.70), (x*.8, .03, 1.45), (x*.3, .07, 1.30)], .003, WHITE, 5))
    return m.join(P.box(.12, .10, .20, WHITE, .015, (0, .06, 1.2))).join(P.box(.08, .004, .05, LIT, 0, (0, .112, 1.25))).join(P.box(.06, .04, .05, DARK, 0, (0, 0, 1.2)))


def kidney(mat=STEEL):
    """Kidney dish."""
    pts = [(.10*math.cos(t), .05*math.sin(t)-(.022*math.cos(t)**2 if math.sin(t) < 0 else .022*math.cos(t)**2)*1.0) for t in np.linspace(0, 2*math.pi, 14, endpoint=False)]
    r = lambda k, z: [(x*k, y*k, z) for x, y in pts]
    return D.loops([r(.85, 0), r(1, .035), r(.97, .035), r(.82, .005)], mat, True, True)


def trolley(color=WHITE, seed=0):
    """Drawer trolley on castors, front +Y: a railed top with a dish, bottles and a box of gloves."""
    m = P.box(.62, .44, .70, color, .015, (0, 0, .48)).join(P.box(.66, .50, .03, STEEL, .008, (0, 0, .845)))
    for z, h in ((.22, .17), (.40, .17), (.565, .14), (.715, .14)):
        m.join(D.drawer(.58, h, D.CABINET, RED).turned("z", 180).at(0, .22, z))
    for x in (-.26, .26):
        for y in (-.18, .18):
            m.join(castor(.045, .035).at(x, y, .0))
    m.join(P.tube([(-.31, .20, .86), (-.31, .20, .93), (-.31, -.23, .93), (.31, -.23, .93), (.31, .20, .93), (.31, .20, .86)], .007, STEEL, 6))
    m.join(kidney().at(-.16, .10, .862)).join(P.box(.20, .10, .08, (MED, TEAL, WHITE)[seed % 3], .004, (.16, -.10, .902))).join(D.pad(.08, .04, .03, WHITE, .012).at(.16, -.10, .945))
    for k, c in enumerate(("#6A4A20", "#D9E4E4", "#3F6EA3")):
        m.join(P.lathe([(.024, 0), (.026, .004), (.026, .07), (.012, .088), (.012, .098), (.015, .099), (.015, .115), (0, .115)], [pal(c, .25)]*5+[WHITE]*2, 9, True).at(-.24+k*.065, -.13, .861))
    return m.join(D.handle(.36, STEEL, .011, .05).turned("z", 90).turned("y", 90).at(.31, 0, .74))


def wheelchair():
    m = D.pad(.44, .42, .06, D.BLUE, .025).at(0, .02, .485).join(D.pad(.45, .045, .42, D.BLUE, .02).turned("x", 6).at(0, -.215, .76))
    for e in (-1, 1):
        m.join(P.lathe([(.265, -.012), (.290, -.012), (.295, 0), (.290, .012), (.265, .012), (.265, -.012)], "rubber", 24).turned("y", 90).at(e*.275, -.08, .295))
        m.join(P.lathe([(.243, -.005), (.253, 0), (.243, .005), (.238, 0), (.243, -.005)], STEEL, 20).turned("y", 90).at(e*.305, -.08, .295))
        m.join(P.cyl(.028, .06, STEEL, 10).turned("y", 90).at(e*.275-.03, -.08, .295))
        for a in range(0, 360, 90):                                # pins from the wheel to its push ring
            m.join(P.rod((e*.275, -.08+.25*math.cos(math.radians(a)), .295+.25*math.sin(math.radians(a))), (e*.305, -.08+.243*math.cos(math.radians(a)), .295+.243*math.sin(math.radians(a))), .005, STEEL, 4))
        for a in range(4):
            t = math.radians(45*a)
            m.join(P.rod((e*.275, -.08-.265*math.cos(t), .295-.265*math.sin(t)), (e*.275, -.08+.265*math.cos(t), .295+.265*math.sin(t)), .0035, STEEL, 4))
        m.join(P.tube([(e*.225, .23, .46), (e*.225, -.225, .46), (e*.225, -.255, .95), (e*.225, -.37, .96)], .012, STEEL, 6)).join(P.rod((e*.225, -.27, .953), (e*.225, -.38, .961), .017, BLACK, 7))
        m.join(P.tube([(e*.225, -.24, .68), (e*.225, .16, .68), (e*.225, .22, .62), (e*.225, .23, .46), (e*.20, .38, .16), (e*.20, .40, .12)], .011, STEEL, 6)).join(D.pad(.05, .28, .03, BLACK, .012).at(e*.225, .0, .70))
        m.join(P.rod((e*.225, -.08, .295), (e*.225, -.08, .46), .013, STEEL, 6)).join(P.rod((e*.225, -.08, .295), (e*.225, .26, .22), .010, STEEL, 6)).join(P.rod((e*.225, .23, .46), (e*.225, .26, .16), .011, STEEL, 6))
        m.join(castor(.05, .02).at(e*.225, .26, 0)).join(P.box(.18, .16, .012, DARK, .003, (e*.12, .44, .12)))
    m.join(P.rod((-.225, .1, .46), (.225, -.1, .30), .009, STEEL, 6)).join(P.rod((.225, .1, .46), (-.225, -.1, .30), .009, STEEL, 6))
    return m


def drying_rack():
    """Suit boots on pegs over warm pipes, wall at y = 0."""
    m = P.box(2.2, .03, 1.25, D.CABINET, .006, (0, .015, .85)).join(P.box(2.2, .22, .02, STEEL, .003, (0, .13, .24)))
    for z in (.36, .88):                                           # the lower pegs wait for boots
        m.join(D.pipe([(-1.02, 0, z), (-1.02, .09, z), (1.02, .09, z), (1.02, 0, z)], .020, ORANGE, .05))
        for j in range(4):
            x = -.78+j*.52
            for e in (-1, 1):
                m.join(P.rod((x+e*.075, .02, z+.33), (x+e*.075, .15, z+.40), .010, STEEL, 6))
                if z > .5:
                    m.join(D.boot(e).at(x+e*.075, .075, z+.10))
    m.join(D.gauge(.045).at(.98, .03, 1.40)).join(P.box(.10, .006, .04, "lightamber", 0, (.80, .033, 1.40)))
    return m


def helmet_bench():
    """Double-sided bench where suits are checked: a helmet on a stand, gloves, a hose, a tester with a dial, a tool roll."""
    m = P.box(2.6, 1.0, .05, "wood", .010, (0, 0, .905)).join(P.box(2.4, .80, .80, D.CABINET, .010, (0, 0, .48))).join(P.box(2.3, .70, .09, DARK, 0, (0, 0, .045)))
    for x in (-.80,):
        m.join(P.lathe([(.13, 0), (.13, .012), (.05, .03), (.05, .06), (.10, .075)], DARK, 14, True, True).at(x, 0, .93)).join(D.helmet().at(x, 0, 1.0))
    m.join(P.box(.36, .26, .16, PANEL, .015, (.92, -.18, 1.01))).join(D.gauge(.055).at(.84, -.05, 1.02)).join(D.gauge(.04).at(.98, -.05, 1.01))
    m.join(P.tube([(1.02, -.05, .97), (1.05, .10, .95), (.80, .30, .95), (.45, .20, .95), (.62, .02, .95)], .014, BLACK, 6, .09))
    m.join(P.box(.44, .20, .008, pal("#4E4238", .9), .002, (-.30, .30, .934)))
    for j in range(5):
        x = -.47+j*.085
        m.join(P.box(.014, .10, .007, STEEL, 0, (x, .33, .942))).join(P.cyl(.010, .07, (RED, YELLOW, BLACK)[j % 3], 7).turned("x", 90).at(x, .285, .948))
    for e in (-1, 1):                                              # a pair of gloves
        g = D.pad(.085, .13, .04, pal("#77787A", .9), .018).at(0, 0, .02).join(D.pad(.07, .07, .05, pal("#77787A", .9), .02).at(0, -.09, .025))
        for j in range(4):
            g.join(P.rod((-.031+j*.0207, .05, .018), (-.033+j*.022, .13-.006*abs(j-1.5), .012), .0095, pal("#77787A", .9), 7))
        m.join(g.join(P.rod((-e*.03, -.02, .018), (-e*.075, .04, .013), .0105, pal("#77787A", .9), 7)).turned("z", -12*e).at(-.36+e*.07, -.28, .93))
        for x in (-.8, 0, .8):
            m.join(D.drawer(.74, .32, D.CABINET, RED).turned("z", 180 if e > 0 else 0).at(x, e*.40, .68))
            m.join(P.box(.74, .014, .36, D.CABINET, .003, (x, e*.405, .30)))
    return m


def sled():
    """Rescue sled: a deep orange shell with a lying mat, head block, straps and grab rails, on a wheeled cradle."""
    def ring(gx, gy, z):
        return [(x, y, z) for x, y in P.rounded(.74-2*gx, 2.10-2*gy, max(.03, .28-gx), 4)]
    m = D.loops([ring(.12, .16, .50), ring(.04, .06, .54), ring(0, 0, .64), ring(0, 0, .74), ring(.03, .03, .745), ring(.06, .06, .66), ring(.14, .18, .60)], ORANGE, True, True)
    m.join(D.pad(.46, 1.62, .07, CLOTH, .03).at(0, -.02, .632)).join(D.pad(.34, .24, .09, BLACK, .03).at(0, .66, .70))
    for y in (-.55, 0, .42):
        m.join(D.strap([(-.36, y, .750), (-.20, y, .70), (.20, y, .70), (.36, y, .750)], .05, BLACK)).join(P.box(.08, .07, .022, STEEL, .004, (.10, y, .708)))
    for e in (-1, 1):
        for y in (-.5, .5):
            m.join(D.handle(.30, YELLOW, .012, .045).turned("z", 90).turned("y", 90*e).at(e*.37, y, .69))
        m.join(P.box(.05, 1.7, .04, STEEL, .006, (e*.24, 0, .48)))
        for y in (-.7, .7):
            m.join(P.box(.04, .04, .36, STEEL, 0, (e*.24, y, .30))).join(castor(.06, .02).at(e*.24, y, 0))
    for y in (-.7, .7):
        m.join(P.box(.48, .04, .04, STEEL, 0, (0, y, .22)))
    b = P.lathe([(.045, 0), (.06, .02), (.06, .40), (.035, .46), (.018, .47), (.018, .51)], WHITE, 14, True, True).join(P.cyl(.026, .03, BRASS, 8).at(z=.50))
    return m.join(b.turned("x", 90).at(0, -.38, .555))


def bottles(n=4):
    """Rack of breathing-air bottles, wall at y = 0: valves, a chain rail, a filling hose with a gauge."""
    w = n*.32+.1
    m = P.box(w, .38, .06, DARK, .008, (0, .2, .03)).join(P.box(w, .03, 1.5, D.CABINET, .005, (0, .015, .80)))
    for z in (.45, 1.05):
        m.join(P.box(w, .012, .06, YELLOW, .002, (0, .345, z)))
        for e in (-1, 1):
            m.join(P.box(.012, .33, .06, YELLOW, 0, (e*(w/2-.006), .18, z)))
    for j in range(n):
        x = -n*.16+.32*(j+.5)
        m.join(P.lathe([(.10, .06), (.12, .09), (.12, 1.14), (.105, 1.22), (.06, 1.28), (.032, 1.30), (.032, 1.33)], [(MED, WHITE)[j % 2]]*3+[WHITE]*3, 16, True, True).at(x, .21, 0))
        m.join(P.cyl(.018, .06, BRASS, 8).at(x, .21, 1.33)).join(P.lathe([(.034, 0), (.038, .008), (.034, .016)], RED, 9, True, True).at(x, .21, 1.39)).join(P.cyl(.010, .05, BRASS, 6).turned("x", 90).at(x, .21, 1.36))
        m.join(P.tube([(x, .16, 1.36), (x, .09, 1.42), (x, .05, 1.50)], .008, BLACK, 5))
    return m.join(P.rod((-w/2+.04, .05, 1.50), (w/2-.04, .05, 1.50), .016, STEEL, 8)).join(D.gauge(.05).at(w/2-.12, .03, 1.42))


def reel(color=ORANGE):
    """Hose reel on a bracket on the wall, y = 0: coiled hose between two rims, a nozzle in its clip."""
    m = P.lathe([(.28, .06), (.30, .065), (.30, .075), (.13, .08), (.13, .20), (.30, .205), (.30, .215), (.28, .22), (.05, .222), (.05, .25), (0, .25)], [RED]*8+[STEEL]*2, 24, True)
    for k in range(4):
        for j in range(2 if k < 3 else 1):
            m.join(P.lathe([(.155+.032*j+.018*math.cos(t), .100+.028*k+.018*math.sin(t)) for t in np.linspace(-1.57, 1.57, 4)], color, 22)) if j == 1 or k == 3 else None
    m = m.turned("x", -90)
    m.join(P.box(.16, .07, .54, DARK, .010, (0, .035, 0))).join(D.handle(.10, BLACK, .009, .05).turned("x", -90).at(.17, .21, 0))
    m.join(P.tube([(.17, .14, -.08), (.30, .12, -.20), (.31, .06, -.38)], .017, color, 7, .08)).join(P.cyl(.026, .16, BRASS, 10, r2=.016).at(.31, .06, -.52)).join(P.box(.07, .07, .03, STEEL, .003, (.31, .035, -.42)))
    return m.join(P.box(.40, .012, .06, STEEL, .002, (.16, .006, -.42)))


def globe(r, color, bands):
    """Half a world standing out of the chart table."""
    prof = [(r*math.cos(a), r*math.sin(a)) for a in np.linspace(0, math.pi/2, 8)]
    return P.lathe(prof, [pal(bands[k % len(bands)] if bands else color, .7) for k in range(7)], 24)


def plot_table():
    """Lit chart table: padded rim, sunk glass with rings, routes and worlds, switches along the edge."""
    m = P.box(1.3, 2.0, .10, DARK, 0, (0, 0, .05)).join(P.box(1.4, 2.1, .70, pal("#6A6A66", .6), .02, (0, 0, .44)))
    r = lambda g, z, k: [(x, y, z) for x, y in P.rounded(2.2-2*g, 3.0-2*g, k, 3)]
    m.join(D.loops([r(.05, .78, .10), r(0, .80, .12), r(0, .88, .12), r(.02, .90, .11), r(.10, .90, .05), r(.105, .885, .05)], [D.CABINET, "leather", "leather", "leather", D.CABINET], True))
    m.join(P.sheet(P.rounded(1.99, 2.79, .05, 3), [], .885, pal("#132426", .25)))
    grid = pal("#24484A", .4)
    for k in range(1, 8):
        m.join(P.box(1.98, .004, .001, grid, 0, (0, -1.4+k*.35, .8875)))
    for k in range(1, 5):
        m.join(P.box(.004, 2.78, .001, grid, 0, (-1+k*.4, 0, .8875)))
    for x, y, q, c, b in ((-.35, -.5, .30, "#B98F5E", ("#B98F5E", "#A5764A", "#C9A878")), (.55, .35, .09, "#A5764A", None), (-.6, .8, .07, "#CAD6DA", None), (.62, -.9, .055, "#8E8A82", None)):
        m.join(globe(q, c, b).at(x, y, .886))
        m.join(P.lathe([(q+.10, 0), (q+.104, .002), (q+.108, 0)], "lightgreen", 28).at(x, y, .8868))
    for a, b in (((-.35, -.02), (.45, .30)), ((.5, .46), (-.50, .8)), ((.58, -.80), (.0, -.60))):
        n = 9
        for k in range(n):                                         # routes as rows of lit dashes
            p, q = (np.array(a)+(np.array(b)-a)*t for t in (k/n, (k+.6)/n))
            m.join(P.rod((*p, .888), (*q, .888), .0035, "lightamber", 5))
    for j in range(6):
        m.join(P.cyl(.012, .010, (RED, YELLOW, GREEN)[j % 3], 8).at(1.05, -.9+j*.09, .90))
    return m.join(P.lathe([(.052, 0), (.052, .012), (.044, .014), (.044, .004)], DARK, 12).at(-1.04, 1.2, .90)).join(D.mug(RED).at(-1.04, 1.2, .904))


def status_wall():
    """Big ward board, wall at y = 0: a lit panel in a deep frame, a row of lamps for every patient and lamps along the foot. The rota and the short list hang beside the lamps."""
    m = P.box(3.24, .06, 1.24, BLACK, .015, (0, .03, 0)).join(P.box(3.08, .004, 1.02, LIT, 0, (0, .062, .04)))
    for r in range(7):
        z = .47-r*.14
        m.join(P.box(3.0, .003, .004, pal("#2E6E6A", .3), 0, (0, .0655, z-.07)))
        for c in range(5):
            m.join(P.box(.20, .006, .05, (GREEN, GREEN, YELLOW, MED, RED)[(r*2+c*3) % 5], .002, (.4-c*.36, .066, z)))
        m.join(P.box(.05, .006, .05, ("lightgreen", "lightgreen", "lightamber")[(r*2) % 3], 0, (1.42, .066, z)))
    for name, x, z in (("ward_rota", .78, .30), ("crate_meds", 1.14, .30), ("gannet_rule", .78, -.10), ("shifts", 1.14, -.10)) if fine() else ():
        m.join(paper(name, x, z, .068, 0, 1.25))
    for c in range(8):
        m.join(P.lathe([(.012, 0), (.012, .006), (0, .008)], ("lightgreen", "lightamber")[c % 3 == 2], 8).turned("x", -90).at(-1.4+c*.07, .06, -.55))
    for e in (-1, 1):
        for z in (-.58, .58):
            m.join(P.cyl(.010, .004, STEEL, 6).turned("x", -90).at(e*1.59, .06, z))
    return m


def bin_(color):
    """Pedal bin: tapered body, domed lid, pedal in front (+Y)."""
    r = lambda g, z: [(x, y, z) for x, y in P.rounded(.40-2*g, .36-2*g, .07, 3)]
    m = D.loops([r(.04, 0), r(.035, .02), r(.0, .56)], color, True, True).join(D.loops([r(-.012, .56), r(-.012, .60), r(.03, .65), r(.12, .665)], DARK, True, True))
    return m.join(P.box(.10, .09, .014, STEEL, .004, (0, .19, .035))).join(D.handle(.12, STEEL, .006, .025).turned("x", -90).at(0, .172, .50))


def planter(seed=3):
    """Floor tub with a big leafy plant."""
    m = P.lathe([(.20, 0), (.21, .01), (.27, .46), (.285, .47), (.285, .52), (.26, .52), (.255, .47), (0, .48)], [WHITE]*6+[D.SOIL], 22, True)
    p = D.plant(.03, seed, 16)
    p.f = [f for f in p.f if f[1] in (D.LEAF, D.LEAF2)]
    return m.join(p.moved(np.diag([3.6, 3.6, 3.6, 1.0])).at(0, 0, .07))


def boot_mat(w, d):
    """Ribbed rubber mat."""
    m = P.box(w, d, .012, "rubber", .004, (0, 0, .006))
    for k in range(int(d/.18)):
        m.join(P.box(w-.1, .05, .006, "rubber", 0, (0, -d/2+.12+k*.18, .015)))
    return m


def crane(k, sd, z):
    """Chain hoist on its beam over a dock."""
    x, y = sd*4.4, k.y(65)
    m = P.box(.30, .20, .24, GREY, .02, (x, y, z+2.36)).join(P.box(.05, .24, .16, YELLOW, .004, (x, y, z+2.50))).join(P.cyl(.09, .10, DARK, 14).turned("y", 90).at(x+.15, y, z+2.36))
    for j in range(9):                                             # chain
        m.join(P.box(.026, .010, .055, STEEL, .003).turned("z", 90*(j % 2)).at(x, y, z+2.22-j*.045))
    m.join(P.box(.07, .05, .09, YELLOW, .010, (x, y, z+1.80))).join(P.tube([(x, y, z+1.77), (x, y, z+1.72), (x+.05, y, z+1.67), (x+.02, y, z+1.62), (x-.04, y, z+1.645)], .011, STEEL, 7))
    m.join(P.tube([(x, y+.10, z+2.3), (x+.02, y+.16, z+1.8), (x, y+.14, z+1.35)], .008, BLACK, 5)).join(P.box(.05, .04, .14, YELLOW, .010, (x, y+.14, z+1.28)))
    return m.join(P.cyl(.012, .006, RED, 8).turned("x", -90).at(x, y+.16, z+1.31)).join(P.cyl(.012, .006, GREEN, 8).turned("x", -90).at(x, y+.16, z+1.26))


# ---------------------------------------------------------------- rooms
def signs(k):
    """Room names beside the doors, and the deck number in each stair hall."""
    def cross(s, z, x, text, forward, **kw):               # forward: on the wall's nose side
        k.put(D.sign(text, .11, **kw), x if forward else -x, s+(.062 if forward else -.062), z+1.78, 0 if forward else 180, solid=False)
    # wall, deck floor, name read while walking towards the nose, name read walking aft
    for s, z, ahead, behind in ((40, F1, "TRIAGE", "ENGINEERING"), (70, F1, "STAIRS", "TRIAGE"), (82, F1, "SUIT ROOM", "STAIRS"),
                                (42, F2, "THEATRES", "RECOVERY"), (82, F2, "BURNS WARD", "STAIRS"),
                                (44, F3, "LONG WARD", "LABORATORY"), (60, F3, "RESCUE DOCKS", "LONG WARD"), (70, F3, "STAIRS", "RESCUE DOCKS"),
                                (82, F3, "DAY ROOM", "STAIRS"), (58, F4, "MESS", "CREW BUNKS"), (70, F4, "STAIRS", "MESS"),
                                (82, F4, "OPERATIONS", "STAIRS")):
        cross(s, z, -2.2, ahead, False)
        if (s, z) in ((58, F4), (82, F3)):                 # a galley stands on that side of the wall: over the door instead
            k.put(D.sign(behind, .11), 0, s+.062, z+2.44, 0, solid=False)
        else:
            cross(s, z, -2.2, behind, True)
    for x, s, text in ((-1, 46.5, "THEATRE 1"), (-1, 55.5, "THEATRE 2"), (-1, 65, "IMAGING"), (1, 51, "INTENSIVE CARE"), (1, 65, "PHARMACY")):
        k.put(D.sign(text, .11, MED), x*1.38, s+1.85, F2+1.78, 90*x, solid=False)
    for n, z in enumerate((F1, F2, F3, F4), 1):             # on the washroom wall, seen from stairs and lift
        k.put(D.letters(str(n), .8, GREEN), -4.53, 79.6, z+1.75, -90, solid=False)
        k.put(D.sign("WASHROOM", .08), -4.53, 73.7, z+1.78, -90, solid=False)
        k.put(D.sign("BEDS FIRST", .08, YELLOW, BLACK), 4.53, 77.4, z+1.78, 90, solid=False)


def halls(k):
    for n, z in enumerate((F1, F2, F3, F4)):
        k.put(chairs(4), 4.50, 79.8, z, 90)
        k.put(bin_(WHITE), 4.2, 78.1, z, 90)


def triage(k):
    z = F1
    for sd in (-1, 1):                                     # waiting chairs, backs to the ramp rail
        k.put(chairs(4), sd*2.62, 62.0, z, -90*sd)
    k.put(status_wall(), -5.4, 69.94, z+1.55, 180, solid=False)
    k.put(trolley(WHITE, 0), -4.6, 47.0, z, -90)
    k.put(trolley(ORANGE, 1), 4.6, 50.6, z, 90)
    k.put(trolley(WHITE, 2), 5.0, 56.6, z, 90)
    for x, s in ((-5.2, 44.0), (5.0, 46.6), (-5.2, 52.3)):
        k.put(drip(), x, s, z)
    for s in (56.0,):
        k.put(wheelchair(), -6.3, s, z, -90)
    k.put(bin_(YELLOW), 7.1, 55.3, z, 90)
    k.put(bin_(WHITE), 7.1, 54.8, z, 90)
    k.wall_put(reel(), 60.6, z+1.3, -1, solid=False)
    k.put(D.letters("AMBULANCE RAMP", .34, pal("#D8D4CA", .7)).turned("x", 90).turned("z", 180), 0, 55.0, z+.006, 0, solid=False)


def suits(k):
    z = F1
    k.put(helmet_bench(), -2.6, 87.4, z, 90)
    k.put(helmet_bench(), 2.6, 87.4, z, -90)
    k.put(drying_rack(), 3.4, 82.07, z)
    k.put(bottles(5), -3.6, 82.07, z)
    k.put(boot_mat(1.8, 8.0), 0, 87.0, z, solid=False)
    k.put(trolley(ORANGE, 0), 3.4, 91.6, z, 90)
    k.put(bin_(ORANGE), -4.4, 92.8, z, -90)
    for s in (84.2, 90.6):
        k.beam(s, z+2.8)


def docks(k):
    z = F3
    for sd in (-1, 1):
        k.put(sled(), sd*2.7, 62.6, z)
        k.put(bottles(4), sd*5.7, 60.07, z)
        k.wall_put(reel(YELLOW).join(P.box(.20, .10, .20, STEEL, 0, (0, -.045, 0))), 62.95, z+1.3, sd, solid=False)
        k.put(D.rack(2.0, .45, 1.9, 4, True, 80+sd), sd*4.7, 69.94, z, 180)
        for a, b in ((-1.0, .9), (1.0, .9)):                # stand-clear stripes on the floor before each dock
            for j in range(5):
                k.put(P.box(.12, .5, .006, YELLOW, 0), sd*(5.6+j*.45), 65+a*b, z+.003, 35*sd, solid=False)
        k.ins.join(P.box(5.0, .14, .16, YELLOW, .015, (sd*5.2, k.y(65), z+2.66)))
        k.ins.join(crane(k, sd, z))
    k.put(trolley(ORANGE, 2), -2.4, 68.4, z)
    k.put(bin_(YELLOW), 2.2, 69.7, z, 180)


def operations(ship, k):
    z = F4
    k.put(plot_table(), 1.4, 87.2, z, low=1.0)
    for s in (86.2, 88.2):
        k.put(D.stool(), 2.85, s, z)
    k.put(status_wall(), 5.0, 82.06, z+1.55, 0, solid=False)
    k.wall_put(lambda b: D.cupboard(3.0, .5, .95, .0, 5, back=b(.8)-.02), 85.4, z, -1)      # port side, behind the bridge stair
    k.wall_put(D.rack(2.2, .4, 1.7, 4, True, 91), 88.4, z, -1)
    k.put(D.galley(1.9, .5, upper=False), -3.9, 92.94, z, 180)
    k.put(chairs(3), -5.3, 82.1, z)
    k.put(planter(5), 6.0, 92.4, z)
    ship.term("term_plot", (1.4, k.y(89.0), z+1.0), "map", (0, 1, 0))
