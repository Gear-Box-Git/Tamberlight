"""Tern lower deck: engineer's bay, cargo hold, docking lobby with the stair, airlock."""
import math
import numpy as np
from shipkit import Mesh, borrow, pipes, prims as P, rooms, rot, things, workshop as W
from shipkit.mats import BLACK, BRASS, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from .dims import CARGO_DOOR, DOOR_H, DOOR_W, HULL, LOW, LOW_TOP, LOWER, SIDE_DOOR, STAIR, STAIR_HOLE, UP, Y
from . import fits, inside_parts as I
from .inside_parts import CHROME, COPPER, CREAM, INK, INSET, PANEL, PAPER, PAPER2, WORKTOP, label, wx

Z, TOP = LOW, LOW_TOP
DOOR_X = .6
# Two 1.15 m crates need 2.3 m and the deck gives 2.15 m, so the crate bays are sunk 0.2 m into the floor
CEILING = pal("#A8A59C", .6)
WELL = dict(s0=15.3, s1=23.1, x=1.10, z=LOW-.2)
# the services: one bank along the ceiling from the engineer's bay to the airlock wall, clear of the doors and their signs. x, z, radius
PIPES = [(-.74, TOP-.09, .035, COPPER), (-.635, TOP-.09, .025, STEEL), (-.53, TOP-.09, .035, COPPER), (-.425, TOP-.09, .025, STEEL), (-.33, TOP-.09, .018, RED)]
CRATE_X, CRATE_H = 1.74, 1.15
DOCK_Z = -.98                            # middle of the docking hatch


def add(k):
    ship = k.ship
    R = {n: (a, b) for n, _, a, b in LOWER}
    k.room("engineer", LOWER[0][1], *R["engineer"], LOW, LOW_TOP, 0, wall="lining", floor="grate")
    hold_shell(k, *R["hold"])
    k.room("dockside", LOWER[2][1], *R["dockside"], LOW, LOW_TOP, 0, ceil_hole=STAIR_HOLE)
    k.room("airlock", LOWER[3][1], *R["airlock"], LOW, LOW_TOP, 0, holes=[SIDE_DOOR], gaps=[(1, *SIDE_DOOR[:2])])
    rooms.partition(ship, HULL, 11.1, LOW, LOW_TOP)
    rooms.partition(ship, HULL, 14.7, LOW, LOW_TOP, [dict(name="door_engineer", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("engineer", "hold"), stripe=YELLOW, slide=-1)],
                    mats=("lining", "ribbed"))
    rooms.partition(ship, HULL, 27.5, LOW, LOW_TOP, [dict(name="door_hold", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("hold", "dockside"), stripe=GREEN)],
                    mats=("ribbed", "lining"))
    rooms.partition(ship, HULL, 31.0, LOW, LOW_TOP, [dict(name="door_airlock", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("dockside", "airlock"), airtight=True, stripe=ORANGE, frame=YELLOW, slide=-1)])
    dock_wall(k)
    for s, side in ((14.7, -1), (14.7, 1), (27.5, -1), (27.5, 1), (31.0, -1), (31.0, 1)):
        k.put(I.panel_box(.1, .16, .025, CREAM, ("lightgreen",), 1), DOOR_X+.64, s+side*.05, -.85, 180 if side > 0 else 0)
    engineer(k)
    hold(k)
    dockside(k)
    airlock(k)


# ---------------------------------------------------------------- engineer's bay
def _reactor(l=1.20):
    """The Tern's reactor lying along +Z: bolted end rings, a copper field winding, and a thick port in the front end that shows the lit core.
    Its rings stand on z = 0 and z = l and reach out to .72."""
    dome = lambda e: [(.665, 0), (.655, .030), (.62, .062), (.54, .098), (.43, .124), (.32, .136)][::e]
    ring = lambda z: [(.625, z), (.700, z+.002), (.716, z+.012), (.720, z+.030), (.716, z+.048), (.700, z+.058), (.625, z+.060)]
    m = P.lathe([(0, -.150), (.18, -.148)]+[(r, -h) for r, h in dome(-1)], CREAM, 36)
    body = [(.618, .060), (.618, .250), (.605, .262), (.600, .285)]
    n, z0, z1 = 7, .29, l-.29
    for i in range(n):
        p = (z1-z0)/n
        body += [(.606+.040*math.sin(t), z0+p*(i+.5)-p*.47*math.cos(t)) for t in np.linspace(.2, math.pi-.2, 5)]
    k0, k1 = 3, 4+5*n
    body += [(.600, l-.285), (.605, l-.262), (.618, l-.250), (.618, l-.060)]
    m.join(P.lathe(body, [CREAM if i < 2 or i > k1+1 else W.COPPER if k0 < i < k1-1 else "darkmetal" for i in range(len(body)-1)], 36))
    for z in (0, l-.06):
        m.join(P.lathe(ring(z), "bare", 36))
        for s in (-1, 1):
            m.join(W.bolts(18, .688, .012, .012, STEEL).turned("x", 0 if s > 0 else 180).at(0, 0, z+.030+s*.029))
    m.join(P.lathe([(r, l+h) for r, h in dome(1)], CREAM, 36))
    # front port: a heavy bolted ring, a well, and the core behind thick glass
    e = l+.136
    m.join(P.lathe([(.335, e-.012), (.335, e+.016), (.328, e+.024), (.215, e+.024), (.205, e+.014), (.205, e+.004)], "bare", 30)).join(W.bolts(12, .275, .016, .016, DARK).at(0, 0, e+.024))
    m.join(P.lathe([(.205, e+.006), (.190, e-.060), (.115, e-.150), (.112, e-.150)], "darkmetal", 24)).join(P.cyl(.112, .002, "lightcool", 20).at(0, 0, e-.152))
    for i in range(3):                                       # guard bars over the glow
        m.join(P.rod((-.13, 0, e-.075), (.13, 0, e-.075), .006, STEEL, 8).turned("z", 60*i+15))
    m.join(P.lathe([(.130, 0), (.118, .012), (.106, 0), (.118, -.012), (.130, 0)][::-1], STEEL, 26).at(0, 0, e-.075))
    m.join(P.cyl(.206, .008, "glassclear", 24).at(0, 0, e+.004))
    return m


def _saddle(r=.625):
    """Cradle under the reactor, on a floor .305 below its lowest point; the reactor's axis is at the origin along Y."""
    w, deep = .11, .93
    m = P.lathe([(r, -w/2), (r+.028, -w/2), (r+.028, w/2), (r, w/2), (r, -w/2)], GREY, 24, arc=130).turned("z", -155).turned("x", 90)
    a = [math.radians(t) for t in np.linspace(-150, -30, 13)]
    top = [((r+.02)*math.cos(t), (r+.02)*math.sin(t)) for t in a]
    for (x0, y0), (x1, y1) in zip(top, top[1:]):             # web plate, cut to the curve
        m.join(P.slab([(x0, -deep+.02), (x1, -deep+.02), (x1, y1), (x0, y0)], -.012, .012, GREY).turned("x", 90))
    m.join(P.box(1.16, .20, .022, GREY, .004, (0, 0, -deep+.011)))
    for x in (-.50, -.18, .18, .50):
        h = -math.sqrt(max(0, (r+.02)**2-x*x))
        m.join(P.box(.016, .16, h+deep, GREY, .002, (x*.98, 0, (h-deep)/2)))
    for x in (-.54, .54):
        for y in (-.07, .07):
            m.join(W._hex(.014, .016, STEEL).at(x, y, -deep+.022))
    return m


def _console(w, h, name, words, levels, lamps, dials=2, card=None, d=.10):
    """Machine control panel, centred, back on y = 0: dials over lit level meters, switches, and a guarded stop button."""
    m = P.box(w, d, h, GREY, .012, (0, -d/2, 0)).join(P.box(w-.03, .006, h-.03, pal("#3B4144", .5), .002, (0, -d-.002, 0)))
    y = -d-.005
    m.join(I.label(w*.64, .046, CREAM, text=name).at(-w*.12, y, h/2-.038))
    m.join(W.lamp("lightgreen", .009).at(w/2-.045, y, h/2-.040))
    r = .046
    for i in range(dials):
        m.join(I.gauge(r, turn=(38, -28, 60)[i]).at(-w/2+.075+.112*i, y, h/2-.118))
    n = len(words)
    for i, (word, level) in enumerate(zip(words, levels)):
        x = -w/2+.045+(w-.09)*(i+.5)/n*.70
        m.join(W.meter_bar(.030, .100, level).at(x, y, h/2-.232)).join(I.label(.062, .020, CREAM, text=word).at(x, y, h/2-.298))
    x = w/2-.075
    m.join(P.lathe([(.036, 0), (.036, .004), (.030, .006)], YELLOW, 20, True, True).turned("x", 90).at(x, y, h/2-.215))
    m.join(P.lathe([(.014, .004), (.014, .016), (.024, .018), (.024, .026), (.018, .032), (0, .033)], RED, 18).turned("x", 90).at(x, y, h/2-.215))
    m.join(I.label(.062, .020, CREAM, text="Stop").at(x, y, h/2-.298))
    for i, c in enumerate(lamps):
        q = x-.030+.022*i
        m.join(W.lamp(c, .0065).at(q, y, h/2-.105))
    for i in range(4):
        q = -w/2+.055+.045*i
        if h > .40:
            m.join(W.switch(i != 2).at(q, y, -h/2+.050)).join(W.lamp(("lightgreen", "lightgreen", "lightamber", "lightgreen")[i], .005).at(q, y, -h/2+.078))
    if h > .40:
        m.join(W.knob(.017, 40).at(w/2-.10, y, -h/2+.055)).join(W.knob(.017, -30).at(w/2-.055, y, -h/2+.055))
    return m


def _pump(mat):
    """Coolant pump on a bolted wall plate, reaching out along +Z: volute, coupling, finned motor, terminal box. Outlet up +X at .185, inlet at -X."""
    m = P.lathe([(.262, 0), (.265, .003), (.265, .021), (.262, .024), (.18, .024)], GREY, 32, True).join(W.bolts(8, .240, .012, .013).at(0, 0, .024))
    m.join(P.lathe([(.165, .022), (.196, .040), (.212, .075), (.212, .100), (.196, .135), (.165, .152), (.145, .154), (.145, .166)], "bare", 26))
    m.join(P.lathe([(.158, .154), (.158, .170), (.150, .174), (.060, .176)], "darkmetal", 28)).join(W.bolts(8, .143, .009, .010, STEEL).at(0, 0, .173))
    for s in (-1, 1):                                        # branches off the volute
        m.join(P.lathe([(.075, 0), (.062, .030), (.058, .045)], "bare", 20).moved(P.between((s*.165, 0, .088), (s*.3, 0, .088))))
    m.join(P.cyl(.070, .040, STEEL, 18).at(0, 0, .172))
    prof = [(.060, .204), (.104, .205), (.110, .212)]
    for i in range(8):
        z = .222+.021*i
        prof += [(.112, z), (.128, z+.003), (.112, z+.008)]
    prof += [(.110, .392), (.104, .404), (.080, .410), (.0, .410)]
    m.join(P.lathe(prof, mat, 24, True))
    m.join(P.lathe([(.070, .4102), (.070, .414), (.030, .414), (.030, .4102)][::-1], DARK, 20).flipped())
    m.join(P.box(.055, .085, .10, GREY, .006, (.140, 0, .300))).join(P.box(.040, .07, .002, DARK, 0, (.142, 0, .351)))
    return m.join(W.gland(.013).turned("y", 90).at(.167, 0, .285))


def _bench_drawers(k, xs, s, top, w, deep):
    """Two stacks of drawers that open. The words on them say what is inside, and it is."""
    ship = k.ship
    def sockets(m, w, d):
        for j in range(2):
            for i in range(7):
                m.join(P.lathe([(.012+.0015*i, 0), (.012+.0015*i, .030), (.008+.001*i, .030), (.008+.001*i, .012)], CHROME, 10).at(-w/2+.05+.055*i, -d/2+.07+.09*j, 0))
    def fuses(m, w, d):
        for i in range(6):
            m.join(P.cyl(.017, .20, "glassclear", 8).join(P.cyl(.019, .022, BRASS, 10).at(0, 0, -.002)).join(P.cyl(.019, .022, BRASS, 10).at(0, 0, .180)).turned("x", 90).at(-w/2+.05+.066*i, 0, .021))
    def files(m, w, d):
        for i, c in enumerate((RED, YELLOW, RED, BLACK)):
            m.join(P.lathe([(.007, 0), (.013, .006), (.014, .07), (.008, .10)], c, 12, True, True).join(P.box(.020, .005, .20, STEEL, 0, (0, 0, .20))).turned("x", -90).at(-w/2+.06+.08*i, -d/2+.03, .015))
    def rags(m, w, d):
        for i, c in enumerate((I.BLUE, pal("#A5452E", .9), pal("#B9B0A0", .9))):
            m.join(P.box(.13, .24, .045, c, .018, (-w/2+.08+.145*i, 0, .023)))
    def spares(m, w, d):
        for i in range(3):
            m.join(P.lathe([(.030, 0), (.055, 0), (.055, .014), (.030, .014), (.030, 0)], STEEL, 14).at(-w/2+.09+.14*i, -.05, 0))
            m.join(P.box(.10, .09, .06, I.PAPER2, .003, (-w/2+.09+.14*i, d/2-.08, .03)))
    def heavy(m, w, d):
        m.join(P.box(.30, .20, .16, I.SAGE, .01, (0, .02, .08)).join(P.box(.302, .202, .02, DARK, .004, (0, .02, .13))))
    rows = [(.17, ("Sockets", "Fuses"), (sockets, fuses)), (.25, ("Files", "Rags"), (files, rags)), (.33, ("Pump spares", "Test set"), (spares, heavy))]
    i, z = 0, top
    for h, words, fills in rows:
        z -= h+.006
        for x, word, fill in zip(xs, words, fills):
            i += 1
            part = ship.part(f"drawer_bench_{i}", (x, Y(s), z+h/2), where="inside")
            part.join(W.drawer(w-.010, h, deep, lambda a, b, t=word: I.label(a, b, I.PAPER, text=t), pal("#4F6468", .5), fill))
            ship.moves(part, f"drawer_bench_{i}", slide=-(deep-.07), axis="y")
    return z


def engineer(k):
    """The reactor lies to port, its pumps stand on the aft wall and the spare parts bays to starboard.
    Between the reactor's front end and the bench there is 1.06 m, so that a person (.6 m across) can stand there with a drawer out."""
    ship, ins = k.ship, k.ins
    s0, s1 = 11.15, 14.65
    def pipe(pts, r, mat, **kw):
        kw.setdefault("n", 16 if r > .05 else 11)
        ins.join(W.pipe([(x, Y(s), z) for x, s, z in pts], r, mat, **kw))
    def cable(pts, mats, **kw):
        ins.join(W.cables([(x, Y(s), z) for x, s, z in pts], mats, **kw))
    k.strips((.55,), (12.2, 13.7), TOP, .8)
    k.lamp("engineer", .20, 13.15, -.13, energy=1.9, reach=5, color="#FFE9CC")
    k.alarm_light(.55, 12.95, TOP, "engineer")
    k.wall_panels(11.1, True, [(-2.3, -1.45), (-1.45, -.34), (.98, 1.52)], [(Z+.12, -1.15), (-1.15, -.42)])
    k.wall_panels(14.7, False, [(-2.42, -1.4), (-1.4, -.32)], [(Z+.12, -1.12)])
    k.panels(-1, [12.62, 13.35, 14.02], [(Z+.12, -1.15), (-1.15, -.30)])
    k.panels(1, [14.29, 14.63], [(Z+.12, -1.15), (-1.15, -.10)])
    # ---- reactor
    cx, cz, a, l = -1.42, -1.12, 11.62, 1.20
    ins.join(_reactor(l).turned("x", -90).at(cx, Y(a), cz))
    for s in (a+.16, a+l-.16):
        k.put(_saddle(), cx, s, cz)
    k.solid(-2.5, cx+.76, a-.16, a+l+.16, Z, cz+.72, "furniture")
    k.b(-.60, -.56, s0, 12.98, Z, Z+.008, YELLOW, 0)          # keep-clear line on the floor, round to the port wall
    k.b(-2.35, -.56, 12.98, 13.02, Z, Z+.008, YELLOW, 0)
    k.put(_console(.46, .34, "Reactor", ("Heat", "Flow", "Field"), (.6, .8, .5), ("lightgreen", "lightgreen", "lightamber")), cx+.665, 12.36, -1.06, 90)
    k.b(cx+.55, cx+.67, 12.20, 12.52, -1.16, -.96, DARK, .01)
    k.put(I.card("reactor"), cx+.665, 11.90, -1.02, 90)
    k.b(cx+.60, cx+.663, 11.80, 12.0, -1.12, -.92, GREY, .006)
    k.term("reactor", cx+.82, 12.36, -1.05, "reactor", (1, 0, 0))
    # what goes in and out of it: an air duct aft, the hot pipe forward, the cold return low down
    rz = lambda dx: cz+math.sqrt(.618**2-dx*dx)
    ins.join(W.hose((cx, Y(11.80), rz(0)-.01), (-.52, Y(11.19), -.30), (0, 0, .36), (0, .55, .02), .080))
    k.put(P.lathe([(.125, 0), (.125, .012), (.098, .016), (.098, .045)], GREY, 24, True), cx, 11.80, rz(0)-.030)
    k.put(P.lathe([(.125, 0), (.128, .003), (.128, .016), (.100, .018), (.092, .050)], GREY, 24, True).join(W.bolts(6, .113, .009, .008).at(0, 0, .016)).turned("x", -90), -.52, 11.15, -.30)
    k.put(P.cyl(.095, .060, "bare", 22, bevel=.008), -1.10, 12.70, rz(.32)-.045)
    pipe([(-1.10, 12.70, rz(.32)+.012), (-1.10, 12.70, -.095), (-1.10, s1, -.095)], .055, "bare", joints=(.55,))
    k.put(I.gauge(.040, turn=10), -1.085, 13.05, -.205, 90)
    k.put(P.cyl(.008, .070, BRASS, 10), -1.10, 13.05, -.215)
    # ---- pipes along the ceiling, each bolted to the wall at both ends and clipped between
    runs = [(-2.05, -.075, .070, W.COPPER), (-1.80, -.030, .048, RED), (-.90, .035, .030, W.COPPER), (1.66, .000, .050, pal("#A5A29A", .5)), (1.82, .030, .028, W.COPPER)]
    for x, z, r, mat in runs:
        pipe([(x, s0, z), (x, s1, z)], r, mat)
        for s in (11.85, 13.00, 14.15):
            k.put(W.clip(r, TOP-z), x, s, z)
    for s in (13.35, 14.30):
        k.put(W.clip(.055, TOP+.095), -1.10, s, -.095)
    # ---- drive pumps on the aft wall
    for i, (x, mat) in enumerate(((-.02, pal("#7F8A86", .45, .2)), (.62, pal("#7F8A86", .45, .2)))):
        k.put(_pump(mat).turned("z", 90).turned("x", -90), x, s0, -.95)
        s = s0+.088
        pipe([(x, s, -.72), (x, s, TOP)], .042, W.COPPER, ends=(False, True))
        k.put(W.valve(.040, "bare", size=.078), x, s, -.42, 180)
        pipe([(x, s, -1.18), (x, s, -1.42), (x, s+.16, -1.42), (x, s+.16, Z)], .042, STEEL, ends=(False, True), corner=.09)
        k.put(I.gauge(.036, turn=(20, -15)[i]), x+.11, s+.02, -.60, 180)
        k.tube([(x+.11, s+.015, -.60), (x+.11, s, -.60), (x+.03, s, -.60)], .006, BRASS, 6, .01)
        k.put(I.label(.27, .08, CREAM, text=f"Pump {i+1}"), x-.20, s0, -1.27, 180)
        cable([(x, s0+.285, -.780), (x, s0+.285, -.700), (x+.115, s0+.10, -.655), (x+.18, s0+.012, -.58), (x+.18, s0+.012, TOP)], [BLACK, DARK], r=.007, ties=0, corner=.04)
    k.put(_console(.42, .50, "Main drive", ("Port", "Mid", "Stbd"), (.7, .4, .7), ("lightgreen",)*3), 1.25, s0, -.72, 180)
    # the Wick's rod behind thick glass: grey and dark until the game lights it (docs/WICK_DRIVE.md)
    wx, w, z0, z1 = 1.25, .15, -1.82, -1.08
    k.b(wx-w, wx+w, 11.15, 11.17, z0, z1, INK, 0)
    for a0, a1, b0, b1 in ((wx-w, wx-w+.045, z0, z1), (wx+w-.045, wx+w, z0, z1), (wx-w, wx+w, z0, z0+.07), (wx-w, wx+w, z1-.07, z1)):
        k.b(a0, a1, 11.15, 11.36, b0, b1, GREY, .012)
    k.b(wx-w+.04, wx+w-.04, 11.325, 11.345, z0+.06, z1-.06, "glassclear", 0)
    for z in (z0+.035, z1-.035):
        for x in (wx-w+.03, wx+w-.03):
            k.put(P.cyl(.011, .012, DARK, 6).turned("x", 90), x, 11.358, z, 180)
    for z in (z0+.07, z1-.12):
        k.put(P.cyl(.042, .05, BRASS, 16, bevel=.006), wx, 11.255, z, 0)
    rod = ship.part("wick_rod", (wx, Y(11.255), (z0+z1)/2), where="inside")
    rod.join(P.cyl(.026, z1-z0-.22, pal("#A8A69E", .15), 16).at(z=-(z1-z0-.22)/2))
    k.solid(-.32, 1.48, 11.15, 11.57, Z, -.1)
    k.term("drive", .95, 11.45, -.9, "drive", (0, 1, 0))
    # ---- cable tray over the parts bays, from the drive panel to the hold
    for x in (1.235, 1.425):
        k.b(x-.002, x+.002, s0, s1, .010, .045, STEEL, 0)
    for s in np.arange(s0+.10, s1, .16):
        k.b(1.235, 1.425, s-.012, s+.012, .005, .012, STEEL, 0)
    for s in (11.75, 12.65, 13.55, 14.45):
        for x in (1.225, 1.435):
            k.b(x-.004, x+.004, s-.010, s+.010, .010, TOP, STEEL, 0)
    cable([(1.29, s0+.05, -.47), (1.29, s0+.05, -.03), (1.29, s0+.20, .030), (1.29, s1, .030)], [BLACK, RED, BLACK, YELLOW, GREY], r=.0085, ties=7, corner=.05)
    cable([(1.38, 13.2, .026), (1.38, s1, .026)], [BLACK, BLACK, pal("#3E5C7A", .7)], r=.0095, ties=3)
    cable([(1.38, 13.2, .026), (1.52, 13.2, .026), (1.60, 13.2, -.02)], [BLACK, BLACK], r=.0095, ties=0, corner=.03)
    for x in (1.29, 1.38):
        k.put(P.box(.085, .024, .075, GREY, .002, (0, .008, 0)).join(P.lathe([(.034, .004), (.034, .014), (.027, .018)], BLACK, 16).turned("x", 90)), x, s1-.004, .035)
    # ---- frame of the unit rack along the starboard wall
    X, a, b, c = 1.58, 11.75, 13.0, 14.25
    for s in (a, b, c):
        k.b(X, X+.05, s-.025, s+.025, Z, .02, GREY, .008)
        k.fit(1, X+.04, s-.012, s+.012, Z+.02, .02, PANEL, solid=False)
        for z in np.arange(Z+.15, 0, .55):
            k.put(W._hex(.009, .006, STEEL).turned("y", -90), X, s, z)
    for z in (Z+.04, .0):                                    # the lower one just under the cooler, so it can slide out
        k.b(X, X+.05, a, c, z-.03, z+.03, GREY, .008)
    k.on(1, a, c, Z+.05, .0, INSET, .02, INK)
    k.solid(X, 2.6, a-.03, c+.03, Z, .02)
    units = [("cooler", "Cooler", -1.72, .5, I.BLUE, ("lightgreen",), True), ("shield", "Shield", -1.14, .5, GREEN, ("lightgreen", "lightamber"), False), ("air", "Air plant", -.55, .54, ORANGE, ("lightgreen", "lightgreen"), True)]
    for n, word, z, h, band, li, fins in units:
        k.b(X+.02, 2.42, a+.03, a+.06, z-h/2-.03, z-h/2, STEEL, 0)
        k.b(X+.02, 2.42, b-.06, b-.03, z-h/2-.03, z-h/2, STEEL, 0)
        k.b(X+.02, X+.05, a, b, z-h/2-.045, z-h/2-.012, GREY, .005)
        sm = (a+b)/2
        part = ship.part("unit_"+n, (X-.01, Y(sm), z), where="inside")
        part.join(I.rack_unit(1.10, h, .78, word, band, li, fins).turned("z", -90))
        ship.moves(part, "bay_"+n, slide=-.5, axis="x")
        k.term(n, X, sm, z, n, (-1, 0, 0))
    # fuses: shelf with eight glass tubes, in front of a dark board
    fz = -.86
    k.b(X+.30, X+.34, b+.03, c-.03, fz-.14, -.04, pal("#26282A", .6), .005)
    k.b(X+.03, X+.36, b+.02, c-.02, fz-.18, fz-.14, STEEL, .005)
    for i in range(8):
        s = b+.16+.133*i
        q = ship.part(f"fuse_{i+1}", (X+.20, Y(s), fz), where="inside")
        for z in (0, .31):
            q.join(P.lathe([(.028, z), (.031, z+.003), (.031, z+.027), (.028, z+.030)], BRASS, 14, True, True))
        q.join(P.cyl(.004, .28, "lightwarm", 6).at(z=.03))
        q.join(P.lathe([(.016*math.cos(t)+.0001, .17+.05*math.sin(t)) for t in np.linspace(-1.5, 1.5, 5)], "lightwarm", 8))
        q.join(P.lathe([(.028, .03), (.028, .31)], "glassclear", 14))
        for z in (0, .31):
            k.b(X+.225, X+.30, s-.02, s+.02, fz+z+.002, fz+z+.028, W.COPPER, 0)
            for d in (-1, 1):                                # spring jaws round the cap
                k.b(X+.172, X+.232, s+d*.0335-.0015, s+d*.0335+.0015, fz+z+.004, fz+z+.026, W.COPPER, 0)
        k.b(X+.17, X+.23, s-.034, s+.034, fz-.142, fz-.002, DARK, 0)
        k.put(W.lamp("lightgreen", .008), X+.300, s, fz+.45, -90)
        k.put(label(.085, .045, PAPER, text=f"F{i+1}"), X+.300, s, fz+.390, -90)
    k.term("fuses", X, 13.62, -.7, "fuses", (-1, 0, 0))
    # breakers under the fuses, their cables down into a trunking on the floor
    for i in range(5):
        s = b+.15+.235*i
        k.b(X+.06, X+.42, s-.10, s+.10, -1.50, -1.08, DARK, .012)
        k.b(X+.052, X+.062, s-.085, s+.085, -1.485, -1.095, pal("#3B4144", .5), .003)
        k.b(X+.046, X+.054, s-.035, s+.035, -1.36, -1.23, BLACK, .002)
        up = i != 2
        k.b(X+.010, X+.050, s-.013, s+.013, *((-1.290, -1.255) if up else (-1.335, -1.300)), RED, .005)
        k.put(label(.150, .046, PAPER, text=("Lift", "Drive", "Spare", "Air", "Lights")[i]), X+.052, s, -1.445, -90)
        k.put(W.lamp("lightgreen" if up else "lightamber", .008), X+.052, s, -1.185, -90)
        for q in (-.05, 0, .05):
            k.put(W.gland(.012).turned("x", 180), X+.20, s+q, -1.50)
        cable([(X+.20, s, -1.51), (X+.20, s, -1.68), (X+.20, s+.03*(2-i), -1.80), (X+.20, s+.03*(2-i), -1.90)], [(RED, YELLOW, BLACK), (BLACK, RED, GREY), (BLACK, BLACK, BLACK), (YELLOW, BLACK, RED), (BLACK, GREY, BLACK)][i], r=.012, ties=2, corner=.05, seed=i)
    k.b(X+.09, X+.32, b+.03, c-.03, Z+.02, -1.895, GREY, .010)
    for s in (b+.2, (b+c)/2, c-.2):
        for z in (-1.98, -1.93):
            k.put(W._hex(.007, .005).turned("y", -90), X+.09, s, z)
    k.b(X+.04, X+.5, b+.02, c-.02, -1.53, -1.515, STEEL, 0)
    # two cabinet doors over the fuses; they fold back clear of the way to the hold
    w = (c-b-.05)/2
    for name, s, d in (("hatch_fuses", c-.015, -1), ("hatch_fuses_left", b+.015, 1)):
        door = ship.part(name, (X-.012, Y(s), 0), where="inside")
        door.join(P.box(.03, w-.004, 1.06, PANEL, .008, (0, d*w/2, -.57)))
        door.join(P.box(.012, w*.84, .92, CREAM, .005, (-.02, d*w/2, -.57)))
        door.join(W.pull(.15, .045, .008, RED).turned("y", 90).turned("z", -90).at(-.026, d*(w-.075), -.6))
        for z in (-.2, -.95):
            door.join(P.cyl(.014, .10, STEEL, 12, bevel=.002).at(-.012, d*.004, z-.05)).join(P.box(.006, .055, .08, STEEL, .001, (-.017, d*.030, z)))
        door.join(P.box(.008, w*.8, .9, GREY, .003, (.018, d*w/2, -.57)))
        door.join(I.card("fuse_list").turned("z", 90).at(.022, d*w*.5, -.4))
        if d < 0:
            door.join(I.card("fuse_how").turned("z", -90).at(-.027, d*w*.5, -.42))
        else:
            door.join(I.vent(.3, .3).turned("z", -90).at(-.027, d*w*.5, -.8))
        ship.moves(door, "hatch_fuses", turn=120*d, axis="z")
    # extinguisher by the door, and what to do with it
    k.b(-.24, 0, 14.60, 14.65, -1.80, -1.08, STEEL, .006)
    k.put(P.extinguisher(), -.12, 14.522, -1.72)
    k.term("extinguisher", -.12, 14.5, -1.4, "extinguisher", (0, -1, 0))
    k.put(I.card("fire"), -.12, 14.645, -.6)
    _bench(k, s1)


def _bench(k, s1):
    """Bench across the front of the bay: two stacks of drawers, an open bay for the toolbox, a vice, and the tool wall over it."""
    x0, x1, f, top = -2.20, -.46, 14.08, -1.145
    steel = pal("#5C6B6D", .5)
    split = -1.12
    for x in (x0, split, x1):
        k.b(x-.012, x+.012, f, s1, Z+.10, top, steel, .003)
    k.b(x0, x1, s1-.02, s1, Z+.10, top, steel, 0)
    k.b(x0, x1, f, s1, Z+.10, Z+.118, steel, 0)
    k.b(x0, x1, f+.05, s1, Z, Z+.10, DARK, 0)                  # toe space
    k.b(x0-.012, x1+.012, f+.004, s1, top-.022, top, steel, .003)
    k.b(split, x1, f+.02, s1, -1.60, -1.585, steel, .002)
    k.b((x0+split)/2-.008, (x0+split)/2+.008, f+.02, s1, Z+.10, top, steel, 0)
    _bench_drawers(k, ((x0*3+split)/4, (x0+split*3)/4), f, top-.026, (split-x0)/2-.016, .47)
    k.solid(x0-.2, x1+.02, f-.02, s1, Z, top+.04)
    k.b(x0-.03, x1+.03, f-.045, s1, top, top+.045, "wood", .008)
    k.b(x0-.034, x1+.034, f-.050, f-.045, top+.004, top+.041, STEEL, .001)     # steel edge
    t = top+.045
    k.b(x0-.03, x1+.03, s1-.014, s1, t, t+.09, steel, .002)
    k.put(I.toolbox(RED), (split+x1)/2, 14.32, -1.585, 0)
    k.put(borrow.prop("tote", (.42, .22, .34), "#2F5A5C", "SEALS", step=24), (split+x1)/2, 14.33, Z+.118)
    k.put(W.vice(), -.68, f+.165, t)
    k.put(borrow.prop("meter", step=24), -1.12, f+.20, t, 14)
    k.put(borrow.prop("tin", "#B8923A", "GREASE", step=24), -.98, s1-.10, t, 10)
    k.put(borrow.prop("tin", "#5F7A6A", "FLUX", .036, .085, step=24), -1.10, s1-.09, t, -14)
    k.put(W.spanner(.19).turned("x", -90), -1.42, f+.26, t+.0005, 65)
    k.put(borrow.prop("bins", 4, 1, step=24), -1.86, s1-.13, t)
    # ---- the tool wall
    zc, h, w, xc = -.545, .70, 1.72, -1.33
    pegs = lambda d: (-d, d)
    row, low = .255, -.02
    tools = [(W.spanner(l), -.795+.068*i, row-.017*i) for i, l in enumerate((.27, .235, .205, .18, .155))]
    tools += [(W.screwdriver(l, c, x), -.415+.062*i, row-.045-.027*i, pegs(.0085)) for i, (l, c, x) in enumerate(((.25, RED, False), (.22, YELLOW, True), (.19, RED, False), (.17, BLACK, True)))]
    tools += [(W.hammer(), -.115, row-.03, pegs(.019)), (W.mallet(), .045, row-.045, pegs(.020))]
    tools += [(W.torque_wrench(), .180, row), (W.adjustable(), .290, row), (W.pliers(), .395, row-.055), (W.pliers(.165, YELLOW, True), .490, row-.045)]
    tools += [(W.hacksaw(.30), .695, row), (W.tape_roll(), .575, low-.03), (W.coil(), .725, low), (W.pliers(.26, pal("#3E5C7A", .5), True), .430, low-.08),
              (W.hex_keys(), -.36, low-.02), (W.socket_rail(), -.635, low-.09, ())]
    k.put(W.tool_board(w, h, tools), xc, s1, zc)


# ---------------------------------------------------------------- hold
def hold_shell(k, s0, s1):
    ship, ins, w = k.ship, k.ins, WELL
    half = HULL.half_width(20, LOW, 0)
    for a, b in ((s0, w["s0"]), (w["s1"], s1)):
        ins.join(rooms.floor(HULL, a, b, LOW, INSET-.03, "deck"))
        rooms.sheet(ship, (-half, Y(a)), (half, Y(b)), LOW-.06, .12)
    a, b, x = w["s0"], w["s1"], w["x"]
    ins.join(rooms.floor(HULL, a, b, LOW, INSET-.03, "deck", xs=(-x, x)))
    rooms.sheet(ship, (-x, Y(a)), (x, Y(b)), LOW-.06, .12)
    for sd in (1, -1):
        a, b = fits.well(sd, w["s0"], w["s1"])
        if a > w["s0"]:                                      # no crates there, so the floor runs on to the wall
            ins.join(rooms.floor(HULL, w["s0"], a, LOW, INSET-.03, "deck", xs=(x, 3) if sd > 0 else (-3, -x)))
            rooms.sheet(ship, (min(sd*x, sd*half), Y(w["s0"])), (max(sd*x, sd*half), Y(a)), LOW-.06, .12)
        ins.join(rooms.floor(HULL, a, b, w["z"], .03, "deck", xs=(x, 3) if sd > 0 else (-3, -x)))
        lo, hi = sorted((sd*x, sd*half))
        rooms.sheet(ship, (lo, Y(a)), (hi, Y(b)), w["z"]-.06, .12)
        k.b(sd*(x-.0), sd*(x+.012), a, b, w["z"], LOW, "darkmetal", 0)
        for s, f in ((a, 1), (b, -1)):
            xw = wx(s, LOW)
            k.b(sd*x, sd*xw, s-.006, s+.006, w["z"]-.0, LOW, "darkmetal", 0)
        ins.join((lambda m: m if sd > 0 else m.mirrored())(rooms.lining(HULL, a, b, w["z"]-.12, LOW, INSET, "darkmetal", sides=(1,), holes=[h for h in fits.hull_holes() if h[2] < .5], rows=2)))
    ins.join(rooms.floor(HULL, s0, s1, LOW_TOP, INSET-.03, CEILING, False))
    ins.join(rooms.lining(HULL, s0, s1, LOW, LOW_TOP+.1, INSET, "ribbed", holes=[CARGO_DOOR, *fits.hull_holes()], rows=8))
    for a, b in ((s0, w["s0"]), (w["s1"], s1)):           # tuck the wall below the floor sheet
        ins.join(rooms.lining(HULL, a, b, LOW-.1, LOW, INSET, "darkmetal", rows=1))
    ww = fits.NICHE_X if fits.NOW == "cargo" else min(wx(s, LOW+.3) for s in (s0, s1))
    ship.room("hold", LOWER[1][1], (-ww, Y(s0), LOW), (ww, Y(s1), LOW_TOP), 0)
    k.side_solids(s0, s1, LOW, LOW_TOP, [(-1, *CARGO_DOOR[:2]), *fits.gaps()])


def hold(k):
    ship, w = k.ship, WELL
    s0, s1 = 14.75, 27.45
    c0, c1 = CARGO_DOOR[:2]
    bays = [w["s0"]+1.3*i for i in range(7)]
    ribs = [14.80]+bays+[24.35, 25.55, 26.35, 27.36]
    lights = [15.95, 18.55, 21.15, 24.4, 26.4]
    for s in ribs:
        for side in (1, -1):
            if side < 0 and c0-.15 < s < c1+.15 or fits.open_wall(side, s-.03, s+.03):
                continue
            k.on(side, s-.055, s+.055, (w["z"] if w["s0"] <= s <= w["s1"] else LOW)+.01, TOP-.005, INSET-.01, .10, pal("#D3CFC6", .5), rows=9, bev=.03)
        k.b(-2.45, 2.45, s-.05, s+.05, TOP-.042, TOP+.01, pal("#D3CFC6", .5), .015)
    for side in (1, -1):                                  # door posts, then rails and bolts between ribs
        spans = [(a+.06, b-.06) for a, b in zip(ribs, ribs[1:])]
        if side < 0:
            spans = [(a, b) for a, b in spans if b < c0]+[(24.41, c0-.10)]
        spans = [(a, b) for a, b in spans if b-a > .15 and not fits.open_wall(side, a, b)]
        for z in (LOW+.95, LOW+1.52):
            for a, b in spans:
                k.on(side, a, b, z-.05, z+.05, INSET-.005, .05, GREEN, bev=.012, step=.6)
                for q in ((a+.2, b-.2) if b-a > .8 else ((a+b)/2,)):
                    x = side*(wx(q, z)-.05)
                    k.put(P.cyl(.035, .035, DARK, 10, bevel=.006).turned("x", 90), x, q, z, -90*side)
                    k.put(P.cyl(.02, .05, STEEL, 8).turned("x", 90), x, q, z, -90*side)
        for a, b in spans:                                # bolts down the edges of each wall sheet
            for q in (a+.05, b-.05):
                for z in np.arange(LOW+.2, TOP-.1, .36):
                    if min(abs(z-LOW-.95), abs(z-LOW-1.52)) > .08:
                        k.put(P.cyl(.011, .010, STEEL, 6).turned("x", 90), side*(wx(q, z)+.004), q, z, -90*side)
    # frame round the cargo opening
    for s in (c0-.09, c1+.09):
        k.on(-1, s-.075, s+.075, LOW+.01, TOP-.005, INSET-.01, .06, GREEN, rows=8, bev=.012)
        for i in range(6):
            z = LOW+.2+.32*i
            k.on(-1, s-.075, s+.075, z, z+.12, INSET+.048, .006, YELLOW, bev=.001)
    k.b(-2.60, -2.42, c0-.16, c1+.16, TOP-.075, TOP-.005, GREEN, .01)
    k.b(-2.46, -2.34, c0, c1, LOW, LOW+.006, YELLOW, 0)
    k.put(I.panel_box(.2, .34, .08, YELLOW, ("lightgreen", "lightred"), 2).join(P.box(.15, .07, .28, DARK, 0, (0, .034, 0))), -wx(24.5, -.9)+.05, 24.60, -.86, 90)
    k.term("cargo_door", -2.45, 24.60, -.86, "cargo_door", (1, 0, 0))
    fits.slots_behind(ship, CRATE_H)
    # floor: slotted cargo rails and yellow lines beside the aisle, black tie-down strips in the bays
    for side in (1, -1):
        x = side*w["x"]
        k.b(x-side*.13, x, s0, w["s1"]+.05, LOW-.01, LOW+.008, STEEL, .003)
        k.b(x-side*.19, x-side*.14, s0, s1, LOW-.01, LOW+.004, YELLOW, 0)
        k.b(x-side*.13, x, w["s1"]+.05, s1, LOW-.01, LOW+.008, STEEL, .003)
        for s in np.arange(s0+.15, s1-.1, .2):
            k.b(x-side*.09, x-side*.04, s-.045, s+.045, LOW, LOW+.0095, INK, 0)
        for i, s in enumerate(bays[:-1]):
            if i not in fits.bays(side):
                continue
            for dx in (.35, .95):
                k.b(side*(w["x"]+dx-.035), side*(w["x"]+dx+.035), s+.06, s+1.24, w["z"]-.01, w["z"]+.008, DARK, 0)
            k.b(side*(w["x"]-.002), side*(w["x"]-.014), s+.5, s+.8, LOW-.09, LOW-.03, YELLOW, 0)
            for lvl in (0, 1):
                ship.crate_slot((side*CRATE_X, Y(s+.65), w["z"]+CRATE_H*lvl))
            if fits.open_wall(side, s, s+1.3):
                continue
            k.put(label(.2, .1, YELLOW, text=f"{'S' if side > 0 else 'P'}{i+1}"), side*(wx(s+.65, TOP-.14)-.0), s+.65, TOP-.14, -90*side)
        for s in fits.well(side, w["s0"], w["s1"]):
            k.b(side*w["x"], side*(wx(s, LOW)-.01), s-.05, s+.05, LOW-.01, LOW+.006, YELLOW, 0)
    # ceiling: lights, pipes, cable tray, hoist rail
    k.strips((-1.0, 1.0), lights, TOP-.045, .7)
    for s in lights:                                      # they hang from the ceiling between two frames
        for x in (-1.0, 1.0):
            for d in (-.3, .3):
                k.b(x-.05, x+.05, s+d-.025, s+d+.025, TOP-.046, TOP, STEEL, 0)
    for s in (17.25, 26.95):
        k.b(-.03, .03, s-.12, s+.12, TOP-.040, TOP, DARK, 0)
    for i, s in enumerate((16.0, 19.0, 22.0, 25.6)):
        k.lamp(f"hold_{i+1}", (1.0, -1.0)[i % 2], s, -.25, energy=1.15, reach=6.5)   # by turns under each row, clear of the yellow rail
    k.alarm_light(0, 17.25, TOP-.055, "hold", "y")
    k.alarm_light(0, 26.95, TOP-.055, None, "y")
    pipes.run(k.put, PIPES, 14.75, 27.45, TOP-.042, ribs[1:-1], joints=((1, 17.35), (0, 20.0), (3, 22.6)))
    for z, wd in ((TOP-.06, .13), (TOP-.15, .13)):
        k.b(-wd/2, wd/2, 15.0, 26.6, z-.008, z+.008, YELLOW, 0)
    k.b(-.012, .012, 15.0, 26.6, TOP-.15, TOP-.06, YELLOW, 0)
    for s in (15.0, 26.6):
        k.b(-.08, .08, s-.03, s+.03, TOP-.18, TOP-.05, DARK, .008)
    h = 24.05
    # group "crane": the trolley runs aft along the rail, then the hook comes down on a two-part rope
    top = TOP-.17
    car = ship.part("hoist_car", (0, Y(h), top), where="inside")
    car.join(P.box(.34, .32, .13, YELLOW, .02, (0, 0, -.065))).join(P.box(.20, .13, .10, DARK, .015, (0, .205, -.06)))
    for x in (-.1, .1):
        car.join(P.cyl(.035, .03, STEEL, 12).turned("y", 90).at(x-.015, 0, .03))
    car.join(label(.2, .07, text="250 kg").at(0, -.16, -.065))
    ship.moves(car, "crane", slide=-7.0, axis="y", end=.6)
    drop, rope = .42, None
    for i, r in enumerate((.009, .006)):                      # each half waits inside the rail and the floor above
        low = -.21+.01*i
        rope = ship.part(("hoist_rope", "hoist_hook")[i], (0, Y(h), top), rope.name if rope else car.name, where="inside")
        rope.join(P.rod((0, 0, low), (0, 0, low+drop+.03), r, STEEL, 8))
        ship.moves(rope, "crane", slide=-drop, axis="z", start=.6)
    rope.join(P.cyl(.05, .05, RED, 12, bevel=.01).at(0, 0, -.25))
    rope.join(P.tube([(0, 0, -.25), (0, .045, -.30), (0, .02, -.36), (0, -.04, -.33)], .013, STEEL, 8, .03))
    # hoist box on a post by the bays
    x = wx(23.75, -.95)-.04
    k.put(I.panel_box(.22, .32, .08, YELLOW, ("lightgreen",), 2).join(P.box(.17, .06, .26, DARK, 0, (0, .029, 0))), x, 23.75, -.86, -90)
    k.put(label(.22, .08, text="Hoist"), x+.03, 23.75, -.62, -90)
    k.term("hoist", 2.4, 23.75, -.86, "hoist", (-1, 0, 0))
    # loose straps, trolley, extinguisher, net locker in the open end
    for s, c in ((24.75, YELLOW), (25.0, YELLOW), (25.25, ORANGE)):
        k.put(I.strap_coil(c), wx(s, -.6)-.043, s, LOW+1.42, -90)
    k.put(I.trolley(), 2.02, 26.0, LOW, 0)
    k.solid(1.65, 2.4, 25.35, 26.55, LOW, LOW+.95)
    k.put(P.crate("#B9A884", .6, .42), 2.02, 26.2, LOW+.245)
    k.bs(1.75, 2.45, 26.75, 27.32, LOW, LOW+.9, GREEN, .02)
    k.b(1.72, 2.47, 26.73, 27.34, LOW+.9, LOW+.94, DARK, .008)
    k.put(I.front(.52, .8, GREEN, "left", YELLOW), 1.75, 27.035, LOW+.45, -90)
    k.put(I.toolbox(RED), 2.1, 27.0, LOW+.94, 80)
    k.b(1.34, 1.56, 14.75, 14.79, LOW+.47, LOW+1.17, I.PLATE, .005)
    k.put(P.extinguisher(), 1.45, 14.868, LOW+.55, 180)
    k.put(I.clipboard("stores_count"), -.35, 27.449, -.85)
    k.put(I.card("load_plan"), -1.0, 27.449, -.75)
    k.put(P.box(.64, .062, .124, DARK, .006).join(label(.62, .108, GREEN, WHITE, text="Engineer's bay").at(0, -.031, 0)), DOOR_X, 14.82, .018, 180)
    for sgn, s, turn in ((1, 14.755, 180), (-1, 27.445, 0)):
        for z in (LOW+.95, LOW+1.52):
            for xa, xb in ((-2.4, -.5), (1.6, 2.4)):
                k.b(xa, xb, s-.02, s+.02, z-.05, z+.05, GREEN, .01)
    k.put(I.strap_coil(YELLOW), -1.6, 14.78, LOW+1.45, 180)
    k.put(I.strap_coil(YELLOW), -1.25, 14.78, LOW+1.45, 180)
    k.put(I.strap_coil(YELLOW), -1.7, 27.42, LOW+1.45)


# ---------------------------------------------------------------- docking lobby
def dockside(k):
    ship = k.ship
    s0, s1 = 27.55, 30.95
    k.strips((.25, 1.4), (29.2,), TOP, .9)
    k.lamp("dockside", .6, 29.2, -.2, energy=1.0)
    k.alarm_light(.6, 30.4, TOP)
    st = STAIR
    x, run, rise = (st["x0"]+st["x1"])/2, st["s_foot"]-st["s_top"], UP-LOW
    k.put(P.steps(rise, run, .92, 10, "grate", YELLOW), x, st["s_foot"], LOW, 180)
    for i in range(10):
        k.b(x-.457, x+.457, st["s_foot"]-run*(i)/10-.03, st["s_foot"]-run*i/10+.004, LOW+rise*(i+1)/10-.045, LOW+rise*(i+1)/10+.002, YELLOW, .003)
    # sloped solid through the tread middles, and one for the rail
    a, b = st["s_foot"]+.15, st["s_top"]+.05
    L, ang = math.hypot(a-b, rise), -math.degrees(math.atan2(rise, a-b))
    n = np.array([0, math.sin(math.radians(-ang)), math.cos(math.radians(ang))])
    c = np.array([x, Y((a+b)/2), (LOW+UP)/2])
    ship.solid(tuple(c-n*.015), (1.0, L, .12), rot("x", ang), "ramp")          # a little proud, or feet sink into the treads
    cut = .48
    for xr in (st["x1"]+.0, st["x0"]-.04):
        # ends level with the rail you see, so there is room to turn between it and the bulkhead
        ship.solid((xr+.02, c[1]-cut/2*(a-b)/L, c[2]+.50+cut/2*rise/L), (.04, L-.25-cut, .62), rot("x", ang), "rail")
    # cupboards under the stair
    xi = -st["x1"]+.03
    k.fit(-1, xi, 27.56, 28.95, LOW, LOW+.98, CREAM)
    for i in range(3):
        k.front(-1, xi, 27.57+.46*i, 28.03+.46*i, LOW+.08, LOW+.96, handle="right", mat=GREEN if i == 1 else None)
    k.fit(-1, xi+.05, 28.95, 29.5, LOW, LOW+.42, CREAM)
    k.front(-1, xi+.05, 28.96, 29.49, LOW+.06, LOW+.40)
    k.b(-2.55, -xi, 27.56, 28.97, LOW+.98, LOW+1.01, WORKTOP, .005)
    k.put(P.crate("#C2622D", .4, .3), -1.6, 27.82, LOW+1.01, 6)
    # green lockers to starboard, with a bench between them and suit pegs
    X = 2.0
    k.fit(1, X, 27.95, 29.55, LOW, .02, CREAM)
    for i in range(4):
        k.front(1, X, 27.96+.395*i, 28.355+.395*i, LOW+.1, -.02, mat=pal("#2F6B52", .5), handle="right", grip=STEEL, vent=True)
        k.put(label(.14, .06, text=f"Suit {i+1}"), X-.024, 28.157+.395*i, -.25, -90)
    k.term("lockers_dockside", X, 28.7, -.8, "locker", (-1, 0, 0))
    k.fit(1, 2.05, 29.6, 30.9, LOW, LOW+.42, CREAM)
    k.b(2.02, 2.5, 29.6, 30.92, LOW+.42, LOW+.48, "leather", .02)
    k.front(1, 2.05, 29.61, 30.25, LOW+.05, LOW+.40)
    k.front(1, 2.05, 30.25, 30.89, LOW+.05, LOW+.40)
    k.on(1, 29.65, 30.88, -.62, -.50, INSET, .025, "wood")
    for i, (m, h) in enumerate(((ORANGE, .75), (I.NAVY, .8), (GREEN, .6))):
        k.put(I.coat(m, h), wx(30, -.6)-.027, 29.87+.415*i, -.545, -90)
        k.put(I.peg(), wx(30, -.56)-.024, 29.87+.415*i, -.535, -90)
    k.put(I.boots(), 1.30, 30.77, LOW, 4)                  # clear of the bench drawers
    k.put(I.helmet(WHITE), 2.25, 29.85, LOW+.48, -70)
    for side in (1, -1):
        k.on(side, s0, s1, LOW+.02, LOW+.12, INSET-.004, .02, DARK, bev=.006)
    k.panels(-1, [27.6, 28.5, 29.4, 30.2, 30.9], [(LOW+.15, -1.15), (-1.15, -.3)], rows=2)
    k.panels(1, [29.6, 30.25, 30.9], [(-1.5, -.7), (-.48, 0)], rows=2)
    # forward wall: control panel, warnings
    k.wall_panels(31.0, False, [(-2.3, -1.3), (-1.3, -.45)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.panel_box(.36, .5, .09, GREY, ("lightgreen", "lightgreen", "lightred"), 3, True), -.42, 30.93, -.8)
    k.term("dock_panel", -.42, 30.9, -.8, "dock_panel", (0, -1, 0))
    k.put(label(.36, .1, YELLOW, text="Docking"), -.42, 30.93, -.42)
    k.put(I.card("airlock_steps"), -1.6, 30.936, -.65)
    k.b(1.44, 1.66, 30.91, 30.95, LOW+.52, LOW+1.22, I.PLATE, .005)
    k.put(P.extinguisher(), 1.55, 30.832, LOW+.6)
    k.wall_panels(27.5, True, [(-.4, .02)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.gauge(.09), -.2, 27.57, -.65, 180)
    k.put(I.card("lift_plan"), 1.62, 27.551, -.7, 180)
    k.put(P.box(.34, .12, .42, RED, .012, (0, -.06, 0)).join(P.box(.346, .004, .426, DARK, 0, (0, -.075, 0))).join(P.box(.030, .012, .050, CHROME, .003, (.150, -.122, 0))).join(P.handle(.12, DARK, .008, .035).at(0, -.06, .21)).join(label(.2, .1, text="First aid").at(0, -.12, .08)), 1.62, 27.56, -1.2, 180)
    pipes.run(k.put, PIPES, s0, s1, TOP, (27.95, 29.25, 30.55), joints=((0, 28.6), (3, 29.9)))
    pipes.run(k.put, [(1.92, TOP-.085, .05, pal("#A5A29A", .5))], s0, s1, TOP, (27.80, 30.70))
    k.b(DOOR_X-.45, DOOR_X+.45, 30.62, 30.92, LOW, LOW+.004, YELLOW, 0)
    for i in range(6):
        k.ins.join(P.slab([(0, 0), (.07, 0), (.17, .3), (.10, .3)], .004, .006, INK).at(DOOR_X-.43+.15*i-.0, Y(30.62), LOW))


# ---------------------------------------------------------------- airlock
def dock_wall(k):
    """The wall ahead of the airlock, with a round hole for the hatch and the crawl tube to the docking port."""
    W, top, r, ins = .66, DOCK_Z+.66, .5, k.ins
    hole = [(0, 2*W, top-LOW)]
    ins.join(rooms.wall(HULL, 33.35, LOW, LOW_TOP, INSET-.03, "lining", hole, False))
    ins.join(rooms.wall(HULL, 33.45, LOW, LOW_TOP, INSET-.03, "lining", hole, True))
    k.solid(-2.7, 2.7, 33.35, 33.45, LOW, LOW_TOP, "wall")
    n = 40
    ang = [2*math.pi*(i+.5)/n+math.pi/4-math.pi/n for i in range(n)]          # so the corners fall on points
    box = [(W*math.cos(t)/max(abs(math.cos(t)), abs(math.sin(t))), W*math.sin(t)/max(abs(math.cos(t)), abs(math.sin(t)))) for t in ang]
    v = [(x, Y(33.35), DOCK_Z+z) for x, z in box]+[(r*math.cos(t), Y(33.35), DOCK_Z+r*math.sin(t)) for t in ang]
    ins.join(Mesh().add(v, [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], CREAM))
    k.b(-W, W, 33.35, 33.45, LOW, DOCK_Z-W, CREAM, 0)
    # tube: steps up over the nose wheel's well, then widens to the port in the nose
    def at(f, d=0):
        s = 33.35+(36.80-33.35)*f
        return (0, s, float(np.interp(s, (33.35, 33.88, 36.8), (DOCK_Z, -.70, -.45)))), float(np.interp(s, (33.88, 36.8), (r, .70)))-d
    def hoop(f, d=0):
        (_, s, z), q = at(f, d)
        return [(q*math.cos(t), Y(s), z+q*math.sin(t)) for t in ang]
    def band(a, b, mat):
        ins.join(Mesh().add(a+b, [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], mat, smooth=True))
    fs = [0, .1536, .36, .57, .79, 1]
    for a, b in zip(fs, fs[1:]):
        band(hoop(a), hoop(b), CREAM)
        band(hoop(b-.02), hoop(b-.018, .03), STEEL), band(hoop(b-.018, .03), hoop(b-.004, .03), STEEL)
    ins.join(Mesh().add(hoop(1), [tuple(range(n))], STEEL))                    # inside of the outer hatch
    k.put(P.lathe([(.42, 0), (.42, .03), (.30, .07), (0, .08)], GREY, 32).turned("x", 90), 0, 36.80, -.45)
    k.put(I.valve(.16, YELLOW), 0, 36.722, -.45)
    for f in (.25, .46, .68, .89):                                             # pull yourself along
        (_, s, z), q = at(f)
        k.put(P.handle(.3, YELLOW, .014, .06).turned("z", 90), 0, s, z-q)
    (_, s, z), q = at(.5)
    k.put(P.box(.10, .5, .02, "light", .004), 0, s, z+q-.02)
    k.lamp("dock_tube", 0, s, z+.2, energy=.35, reach=2.6)


def airlock(k):
    s0, s1 = 31.05, 33.35
    k.strips((0,), (32.2,), TOP, 1.1)
    k.lamp("airlock", 0, 32.2, -.2, energy=.9, reach=5)
    k.alarm_light(-.8, 32.2, TOP, None, "y")
    ring, leaf = I.hatch(.5)
    k.put(ring, 0, 33.34, DOCK_Z)
    hinge = (-.56, Y(33.34)-.05, DOCK_Z)
    door = k.ship.part("hatch_dock", hinge, where="inside")
    door.join(leaf.at(.56, .05, 0))
    door.join(P.box(.07, .07, .22, YELLOW, .01))
    k.ship.moves(door, "hatch_dock", turn=-105, axis="z")
    k.solid(-.7, .7, 33.2, 33.36, LOW, 0)
    k.b(-.75, .75, 33.0, 33.3, LOW, LOW+.005, YELLOW, 0)
    k.term("dock_hatch", 0, 33.2, -1.0, "dock_hatch", (0, -1, 0))
    d0, d1 = SIDE_DOOR[:2]
    for s in (d0-.07, d1+.07):                            # frame round the outer door
        k.on(1, s-.055, s+.055, LOW+.01, TOP-.01, INSET-.01, .05, YELLOW, rows=8, bev=.012)
    k.on(1, d0-.12, d1+.12, -.045, TOP-.012, INSET-.01, .05, YELLOW, bev=.01)
    k.b(2.0, 2.44, d0, d1, LOW, LOW+.005, YELLOW, 0)
    for i in range(6):
        k.b(2.0, 2.44, d0+.04+.165*i, d0+.12+.165*i, LOW+.005, LOW+.007, INK, 0)
    k.put(I.panel_box(.24, .42, .09, GREY, ("lightgreen", "lightred"), 2, True), wx(33.05, -.85)-.02, 33.05, -.85, -90)
    k.term("airlock", 2.3, 33.0, -.85, "airlock", (-1, 0, 0))
    k.put(I.lift_handle(.5), wx(31.38, -.95)-.0, 31.38, -.95, -90)
    # port wall: suit hooks over a bench, bottles
    k.fit(-1, 2.0, 31.3, 32.75, LOW, LOW+.42, CREAM)
    for i in range(3):
        k.front(-1, 2.0, 31.31+.477*i, 31.787+.477*i, LOW+.05, LOW+.40, grip=INK)
    k.b(-2.48, -1.97, 31.28, 32.77, LOW+.42, LOW+.47, "leather", .018)
    k.panels(-1, [31.1, 31.7, 32.3, 32.9, 33.3], [(LOW+.52, -.85), (-.68, .05)], rows=2)
    k.on(-1, 31.1, 33.3, -.83, -.70, INSET, .03, GREEN)
    for i in range(5):
        s = 31.4+.3*i
        x = -(wx(s, -.76)-.03)
        k.put(I.peg(), x, s, -.765, 90)
    k.put(I.coat(pal("#D9D3C4", .9), .72), -(wx(31.7, -.76)-.032), 31.70, -.775, 90)
    k.put(I.strap_coil(ORANGE), -(wx(32.6, -.76)-.03), 32.75, -.80, 90)
    k.put(I.helmet(ORANGE), -2.2, 31.55, LOW+.47, 75)
    k.put(I.boots(), -2.2, 32.32, LOW+.47, 80)            # on the bench, clear of the drawers
    for i in range(2):
        s = 32.95+.21*i
        k.put(I.bottle(.085, .95, (GREEN, WHITE)[i]), -2.22, s, LOW+.02)
        for z in (LOW+.30, LOW+.70):
            k.put(I.bracket(.085, wx(s, z)-2.22, YELLOW), -2.22, s, z, 90)
    k.solid(-2.5, -2.1, 32.82, 33.3, LOW, LOW+1.0)
    k.tube([(-2.22, 32.91, LOW+1.0), (-2.22, 32.86, LOW+1.0), (-2.22, 32.86, -.17), (-2.22, 33.27, -.17), (-.78, 33.27, -.17), (-.78, 33.36, -.17)], .016, COPPER, 8, .05)
    k.put(pipes.collar(.016), -.78, 33.35, -.17)
    k.wall_panels(31.0, True, [(-2.2, -1.2), (-1.2, -.45)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.wall_panels(33.4, False, [(-2.0, -.75), (.75, 2.0)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.card("hatch_checks"), 1.35, 33.33, -.65)
    k.put(I.gauge(.09), 1.2, 33.33, -1.0)
    k.put(I.gauge(.06), 1.42, 33.33, -1.0)
    k.on(-1, s0, s1, LOW+.02, LOW+.12, INSET-.004, .02, DARK, bev=.006)
