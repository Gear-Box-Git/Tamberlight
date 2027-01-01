"""Halloran Volt Meridian: a 90 m passenger ferry built like a racer. 162 seats, one rocket, no patience.

Lower deck: engine room, hold, boarding lobby with the belly ramp. Upper deck: bar, washrooms, cabin,
stair hall, crew quarters, cockpit.
"""
import functools
import math
import numpy as np
from shipkit import guns, Atlas, Hull, Mesh, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal
from arc_44 import volt as V

LENGTH, ORIGIN, GROUND = 90.0, 40.0, -6.68
LOW, LOWC, UP, UPC, FLIGHT = -3.5, -1.1, -.7, 1.9, -.3                  # floors and ceilings
ENGINE, HOLD, LOBBY, FRONT = 12.5, 26.0, 50.0, 63.0                    # lower bulkheads
BAR, WASH, CABIN, HALL, CREW, COCKPIT, DASH = 17.5, 24.6, 27.5, 50.0, 57.5, 63.5, 71.2
y = lambda s: s-ORIGIN

HULL = Hull([(5.5, 3.15, -3.75, 2.55, -.6, 2, 2), (10, 4.9, -3.95, 2.72, -1.0, 2.2, 3), (15, 6.35, -4, 2.75, -1.5, 2.4, 10),
             (22, 6.45, -4, 2.75, -1.6, 2.5, 14), (32, 5.9, -4, 2.75, -1.6, 2.5, 12), (45, 5.65, -4, 2.75, -1.6, 2.5, 12),
             (56.5, 6.1, -4, 2.75, -1.6, 2.4, 14), (62, 5.3, -4, 2.7, -1.6, 2.35, 8), (66, 4.55, -3.98, 2.5, -1.6, 2.3, 5.5),
             (69, 3.95, -3.92, 1.98, -1.6, 2.2, 4), (72, 3.4, -3.8, 1.12, -1.65, 2.1, 3.4), (75, 2.75, -3.66, .12, -1.85, 2, 2.8),
             (82, 1.45, -3.38, -1.38, -2.4, 2, 2.2), (88.6, .32, -3.12, -2.68, -2.9, 2, 2)], ORIGIN, round_nose=.35)
Q = HULL.q_at


def box_hull(x):
    """A square-cornered stand-in hull, so the room tools make straight-sided rooms between the tanks."""
    return Hull([(0, x+.14, -4.6, 0, -2.3, 60, 60), (90, x+.14, -4.6, 0, -2.3, 60, 60)], ORIGIN)


NARROW, WIDE = box_hull(3.4), box_hull(5.0)
WQ = (Q(40, .22), Q(40, .72))                                           # the window line, by distance round the hull
ROWS = [28.75+1.18*k for k in range(18)]                                # leaves 72 cm to get in between the rows
WINDOWS = [18.9, 20.2, 21.5, 22.8]+[s-.1 for s in ROWS]+[51.4, 52.7, 54.0, 55.3, 58.9, 60.2, 61.5]
WW = .34
RAMP = (56.0, 62.2, 1.5)
RQ = V.q_below(HULL, 59, RAMP[2])
CANOPY = (67.6, 74.6, Q(70, .42), Q(70, .42, True))
WING = V.Blade([(0, y(62), y(8.6), .9), (1.4, y(56.5), y(8.4), .9), (3.4, y(48), y(8.2), .85), (7.2, y(36.5), y(8.0), .7),
                (20.6, y(17.5), y(9.5), .2)], (5.2, -2.3), -1)
FIN = V.Blade([(0, y(18.5), y(6.6), .5), (7.45, y(9.6), y(4.6), .14)], (3.3, 1.9), 72)
PANELS = [(2.6, 7.0, .42, .80), (7.5, 12.6, .30, .76), (13.1, 18.6, .24, .74)]
FLAPS = [("flap", 1.8, 9.0), ("flap_tip", 9.0, 19.6)]
LIFT_X, LIFT_S, LIFT_R = 4.68, (ORIGIN-16.2, ORIGIN+16.2), .82
SPLIT = 45.0


class Skin(V.Skin):
    """The hull is painted in two halves, fore and aft, to get enough detail."""

    def __init__(self, ship, regs):
        super().__init__(ship, HULL, regs[0], 1.25, 64)
        self.regs = regs

    def cover(self, name, hole, *a, **k):
        self.reg = self.regs[hole[0] >= SPLIT]
        return super().cover(name, hole, *a, **k)

    def close(self):
        k = detail()
        s = HULL.lines(self.step*(1, 1.8, 4)[k], [e for c in self.holes for e in c[:2]]+[SPLIT])
        q = HULL.qlines(int(self.around/(1, 1.6, 3)[k]), [e for c in self.holes for e in c[2:]])
        for reg, part in zip(self.regs, ([v for v in s if v <= SPLIT], [v for v in s if v >= SPLIT])):
            self.ship.outside.join(HULL.skin(part, q, "paint", reg.uv, holes=self.holes))


@functools.cache
def paint():
    at = Atlas(4096, 4096, V.INK, rough=.5, seed=90)
    at.px_per_m = 58
    per = int(58*max(HULL.perimeter(s) for s in np.linspace(5.5, 88, 40)))
    seams = [5.5, 8.5, 12, 15.6, 19, 22.5, 26, 30, 34.5, 39, 45, 48, 52.4, 56, 59.4, 62.8, 66, 69.5, 73, 76, LENGTH]
    def hull(a, b):
        r = at.region(2610, per, a=(a, b), b=(0, 1))
        V.livery(r, HULL, seams, 78.5, "12", "", "", (63.4, 66.0, -1.55, 1.05), 4.6, tail=9, px=150)
        for port in (False, True):
            w = [1-WQ[1], 1-WQ[0]] if port else WQ
            r.rect(17.9, w[0]-.004, 62.6, w[1]+.004, "#0F0E0E", rough=.35)
            for z in (w[0]-.0055, w[1]+.0055):
                r.line([(17.9, z), (62.6, z)], 2.5, V.WHITE)
            for s in WINDOWS:
                r.rect(s-WW/2, w[0], s+WW/2, w[1], "#141A1C", rough=.08)
            r.text("HALLORAN VOLT", 53.0, Q(53, -.62, port), 74, V.WHITE, turn=port, tracking=5)
            r.text("MERIDIAN", 41.5, Q(41.5, -.62, port), 74, V.WHITE, turn=port, tracking=12)
            r.line([(s, Q(s, .30-max(0, s-70)*.09, port)) for s in np.linspace(66.6, 75.2, 28)], 3, V.LINE)
        for q in (RQ+.004, 1-RQ-.004):                                  # yellow edge round the ramp
            r.line([(55.9, q), (62.3, q)], 4, V.LINE)
        return r
    aft = hull(0, SPLIT)
    S, lo, hi = WING.span, y(7.8), y(62.2)
    star = at.region(740, 1930, a=(0, S), b=(lo, hi))
    fin = at.region(440, 280, a=(y(4.4), y(18.7)), b=(0, FIN.span))
    fore = hull(SPLIT, LENGTH)
    port, under = at.region(740, 1930, a=(-S, 0), b=(lo, hi)), at.region(370, 960, a=(0, S), b=(lo, hi))
    for reg, sg in ((star, 1), (port, -1), (under, 1)):
        m = lambda u, b, sg=sg: (sg*u, b)
        V.paint_blade(reg, WING, m, (1.8, 4.6, 7.25, 10, 12.85, 15.8, 18.8), .02, 36, .84)
        if reg is under:
            reg.tiles(0, lo, S, hi, 14, "#262422")
            continue
        for p in PANELS:
            V.paint_heat(reg, WING, m, *p, ribs=22)
        u, b = WING.local(4.9, .60)
        reg.text("12", sg*u, b, 120, V.WHITE)
    m = lambda u, b: (b, u)
    V.paint_blade(fin, FIN, m, (1.5, 3.2, 4.9, 6.3), .05, 34, .74)
    fin.poly([m(*FIN.local(u, c)) for u, c in ((6.3, .05), (7.45, .05), (7.45, 1), (6.3, 1))], V.RED)
    wing_uv = lambda sg: (lambda side, u, b: (star if sg > 0 else port).uv(sg*u, b) if side > 0 else under.uv(u, b))
    return at, (aft, fore), wing_uv, (lambda side, u, b: fin.uv(b, u))


def build():
    ship = Ship("meridian", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, regs, wing_uv, fin_uv = paint()
    skin = Skin(ship, regs)
    belly_ramp(ship, skin)
    lower(ship)
    upper(ship, skin)
    cockpit(ship, skin)
    outside(ship, skin, wing_uv, fin_uv)
    skin.close()
    guns.turret(ship, "turret_1", (0, 13.2), "Lash", 6, "Halloran", scale=1.3)
    guns.turret(ship, "turret_2", (0, -11.2), "Lash", 6, "Halloran", "down", scale=1.3)
    for k, (side, *at) in enumerate((("right", -6, -1),)):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Halloran", side, scale=1.3)
    return ship


YZ = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])   # slab outline (y, z), thickness along x


# ---------------------------------------------------------------- outside
def outside(ship, skin, wing_uv, fin_uv):
    out = ship.outside
    out.join(V.nozzle(3.0, 9.0, .3, 72, 11).moved(chain(T(0, y(0), -.6), V.AFT)))
    ship.engine("engine_main", (0, y(0), -.6), (0, -1, 0), 3.0)
    n = (61, 33, 17)[detail()]
    ring = [HULL.point(5.5, q) for q in np.linspace(0, 1, n)[:-1]]
    out.join(P.slab([p[::2] for p in ring], 0, .05, "foil").moved(chain(T(0, y(5.5)+.4, 0), rot("x", 90))))
    out.join(P.tube(ring+ring[:1], .10, V.TITAN, 8))
    if detail() < 2:                                                    # struts from the tail ring to the engine
        for k in range(12):
            a = 2*math.pi*k/12
            out.join(P.rod((3.0*math.cos(a), y(5.6), -.6+3.0*math.sin(a)), (1.7*math.cos(a+.3), y(5.95), -.6+1.7*math.sin(a+.3)), .06, V.TITAN))

    skin.glass(skin.cut(*CANOPY), (69.9,), .045, cols=(.5-.035, .5+.035))
    spine = skin.cut(15.0, 47.0-2.4, .478, .522)
    skin.vent(spine, .30, 0, "darkmetal")
    if detail() < 2:
        for x, m, r in ((-.45, V.ORANGE, .05), (-.27, STEEL, .08), (-.08, V.ORANGE, .05), (.10, pal("#8A6A3E", .35, .85), .08), (.28, V.ORANGE, .05), (.45, STEEL, .05)):
            out.join(P.rod((x, y(15.1), 2.58), (x, y(44.5), 2.58), r, m))
        for s in np.arange(16.5, 44, 2.0):
            out.join(P.box(1.24, .14, .10, "bare", .02, (0, y(s), 2.66)))
    for a, b in ((16.0, 22.0), (23.0, 29.5), (30.5, 37.0), (38.0, 44.0)):
        for q0, q1 in ((.405, .419), (.581, .595)):
            skin.vent(skin.cut(a, b, q0, q1), .16, 22)

    # legs: the nose leg folds aft under the crew deck, the main legs fold aft beside the engine room
    nose_s, main_s = ORIGIN+27.9, ORIGIN-19.8
    qn = V.q_below(HULL, 66, .75)
    for sg, side in ((1, "right"), (-1, "left")):
        hole = skin.cut(63.7, 68.6, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.well(hole, 1.7)
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 92, "high" if sg > 0 else "low", 0, .35, .08)
        q = sorted((V.q_below(HULL, 18.6, sg*4.70), V.q_below(HULL, 18.6, sg*6.12)))
        hole = skin.cut(16.3, 21.0, *q)
        skin.well(hole, 1.45)
        skin.cover(f"gear_door_{side}", hole, "gear", 88, "high" if sg > 0 else "low", 0, .35, .08)
        leg = ship.part(f"gear_{side}", (sg*5.46, y(main_s), -3.05))
        leg.join(P.gear_leg(-GROUND-3.05, 2, .74, .40, .17, .74))
        if fine():
            leg.join(P.rod((0, .9, -.35), (0, .12, -1.9), .07, STEEL, 10))
        ship.moves(leg, "gear", turn=-88, axis="x", start=.3, end=1, rest=1)
        ship.foot(f"gear_{side}", (sg*5.46, y(main_s), GROUND))
    leg = ship.part("gear_nose", (0, y(nose_s), -3.12))
    leg.join(P.gear_leg(-GROUND-3.12, 2, .55, .30, .14, .62))
    ship.moves(leg, "gear", turn=-88, axis="x", start=.3, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))

    for s, end in zip(LIFT_S, ("aft", "fore")):
        for sg, side in ((1, "right"), (-1, "left")):
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.95)), V.q_below(HULL, s, sg*(LIFT_X+.92))))
            hole = skin.cut(s-1, s+1, *q)
            skin.well(hole, 2.5, top=-1.35)
            skin.cover(f"lift_cover_{end}_{side}", hole, "lift", 96, end, thick=.09)
            if detail() < 2:
                out.join(V.lift_engine(LIFT_R, 2.4).at(sg*LIFT_X, y(s), -3.88))
            ship.engine(f"engine_lift_{end}_{side}", (sg*LIFT_X, y(s), -3.9), (0, 0, -1), LIFT_R, "lift", bay="lift")

    def wing(sg, side, flip):
        uv = wing_uv(sg)
        for u0, u1, c1 in ((0, 1.8, 1), (1.8, 19.6, .84), (19.6, WING.span, 1)):
            out.join(flip(WING.piece(u0, u1, 0, c1, uv=uv, step=1.6)))
        for name, u0, u1 in FLAPS:
            V.control(ship, f"{name}_{side}", f"flap_{side}", WING, sg, flip, u0, u1, .84, -26, uv, .04)
        for k, p in enumerate(PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+1}", WING, sg, flip, *p, uv, 26)
        tip = WING.at(WING.span, .5)
        out.join(flip(V.tip_pod(.24, 9.5).at(*tip)))
        for d in (1, -1):
            ship.engine(f"engine_tip_{'up' if d > 0 else 'down'}_{side}", (sg*tip[0], tip[1], tip[2]+.24*d), (0, 0, d), .13, "small")
        out.join(flip(FIN.piece(0, .8, .74, 1, uv=fin_uv))).join(flip(FIN.piece(0, 7.45, 0, .74, uv=fin_uv, step=1.5)))
        V.control(ship, f"rudder_{side}", f"rudder_{side}", FIN, sg, flip, .8, 7.45, .74, 25*sg, fin_uv, .03)
        if detail() < 2:
            out.join(flip(P.nav_light("lightgreen" if sg > 0 else "lightred", .08).turned("x", -90).at(tip[0], tip[1]+4.6, tip[2])))
            top = FIN.at(7.45, .3)
            out.join(P.nav_light("light", .06).at(sg*top[0], top[1], top[2]-.03))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.2), tip[1]+4.6, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .8, 12, "nav")
    V.both(ship, wing)

    for name, s, q in (("nose_side", 76.2, .27), ("nose_up", 76.2, .42), ("nose_down", 76.6, .12), ("tail_side", 9.0, .27)):
        V.jets(ship, HULL, name, s, q, 4, .13)
    V.belly_camera(ship, (0, y(66.5), -4.02))
    ship.lamp("light_landing", (0, y(74), -3.85), "#FFF4E0", 20, 220, "landing", (0, .8, -.6))
    if fine():
        out.join(P.rod((0, y(88), -2.9), (0, y(90), -2.94), .03, STEEL, 8))
        for sg in (1, -1):
            for ds in (0, .5):
                out.join(P.cyl(.14, .03, "light", 16).moved(V.on_hull(HULL, 77.2+ds, .5+sg*.36)))
            for s in (48.5, 58):                                        # hand rails on the roof for the ground crew
                p = [HULL.point(s+k, .5+sg*.045, .28) for k in (0, 2.2, 4.4)]
                out.join(P.rail(p, .02, V.ORANGE, True, 2.6))
        for s, l in ((14, "lightred"), (50, "light")):
            out.join(P.nav_light(l, .07).at(0, y(s), HULL.params(s)[2]))
        for s, h in ((48.6, .9), (60.5, .6)):                           # aerials
            z = HULL.params(s)[2]
            out.join(P.slab([(y(s), z-.05), (y(s)+.5, z-.05), (y(s)+.18, z+h), (y(s), z+h)], -.02, .02, V.COMP).moved(YZ))
    V.shapes(ship, HULL, (5.5, 15, 32, 56, 69, 78, 88))
    ship.shape("nozzle", [(3*np.cos(a), y(b), -.6+3*np.sin(a)) for a in np.arange(0, 6.28, .785) for b in (0, 5.5)])
    V.blade_shape(ship, V.Blade(WING.a[:3], WING.root, -1), "wing_root")
    V.blade_shape(ship, V.Blade(np.r_[WING.a[2:]], WING.root, -1), "wing_far")
    V.blade_shape(ship, FIN, "fin")


# ---------------------------------------------------------------- the ramp
def belly_ramp(ship, skin):
    """The way aboard: hinged at its aft edge, it drops its nose to the ground."""
    a, b, x = RAMP
    turn, hz, run = 26.0, -3.96, b-a
    H = np.array([0, y(a), hz])
    ramp = ship.part("door_ramp", tuple(H))
    for q in ((0, RQ), (1-RQ, 1)):
        hole = skin.cut(a, b, *q)
        ramp.join(HULL.patch(*hole, "paint", skin.regs[1].uv, thick=.03, gap=.012, inner=DARK).at(*-H))
    top = lambda d: .40-(.33)*d/run                                     # the wedge thins towards the ground
    ramp.join(P.slab([(.03, .03), (run-.03, .03), (run-.03, top(run)), (.03, top(0))], -x+.03, x-.03, V.COMP).moved(YZ))
    tilt = math.degrees(math.atan2(-.33, run))
    if detail() < 2:
        ramp.join(P.box(2*x-.4, run-.1, .02, "grate").turned("x", tilt).at(0, run/2, top(run/2)+.01))
    if fine():
        for d in np.arange(.35, run-.2, .45):
            ramp.join(P.box(2*x-.5, .05, .025, V.TITAN, .006).turned("x", tilt).at(0, d, top(d)+.03))
        for sg in (1, -1):
            ramp.join(P.box(.05, run-.1, .012, V.LINEP).turned("x", tilt).at(sg*(x-.15), run/2, top(run/2)+.022))
    ship.moves(ramp, "door_ramp", turn=-turn, axis="x")
    ship.door("door_ramp", (0, y(a), LOW), (2*x-.1, 2.3), ("lobby", "outside"), True, seconds=6)
    c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    p = [np.array([0, H[1]+d*c+top(d)*s_, hz-d*s_+top(d)*c]) for d in (0, run)]
    L, ang = np.linalg.norm(p[1]-p[0]), math.degrees(math.atan2(p[1][2]-p[0][2], p[1][1]-p[0][1]))
    nrm = np.array([0, -math.sin(math.radians(ang)), math.cos(math.radians(ang))])
    ship.solid(tuple((p[0]+p[1])/2-nrm*.05), (2*x-.1, L, .1), rot("x", ang), "ramp", "door_ramp", "open")
    ship.solid((0, y((a+b)/2), hz+.18), (2*x, run, .30), rot("x", tilt), "floor", "door_ramp", "shut")
    ship.solid((0, y(a)+.12, LOW-.06), (2*x-.1, .32, .08), kind="floor")      # sill over the hinge
    ship.inside.join(P.box(2*x-.1, .34, .03, V.TITAN, .008, (0, y(a)+.13, LOW-.005)))
    ship.entry("entry", (0, H[1]+run*c+1.6, GROUND), "door_ramp")
    # the edges of the opening, from the belly up to the lobby floor
    o = ship.outside
    for sg in (1, -1):
        o.join(P.box(.05, run, .56, DARK, 0, (sg*(x+.025), y((a+b)/2), -3.75)))
        if fine():
            o.join(P.rod((sg*(x-.05), y(a+1.6), -3.55), (sg*(x-.05), y(a+2.6), -3.55), .04, STEEL))
    for s in (a-.03, b+.03):
        o.join(P.box(2*x+.1, .05, .56, DARK, 0, (0, y(s), -3.75)))


# ---------------------------------------------------------------- lower deck
WALLS = dict(wall_mat="composite", floor_mat="deck", ceil_mat="composite")
MM = ("composite", "composite")


def slide_door(name, joins, x=0, w=1.1, h=2.05, **k):
    return dict(name=name, x=x, w=w, h=h, joins=joins, frame=V.TITAN, **k)


def lower(ship):
    ins = ship.inside
    rooms.room(ship, NARROW, "engine_room", "Engine room", ENGINE, HOLD, LOW, LOWC, 0, **{**WALLS, "floor_mat": "grate"})
    rooms.room(ship, WIDE, "hold", "Hold", HOLD, LOBBY, LOW, LOWC, 0, **WALLS)
    rooms.room(ship, NARROW, "lobby", "Boarding lobby", LOBBY, FRONT, LOW, LOWC, 0,
               floor_hole=(RAMP[0], RAMP[1], -RAMP[2], RAMP[2]), **{**WALLS, "ceil_mat": "lining"})
    rooms.partition(ship, NARROW, ENGINE, LOW, LOWC, mats=MM)
    rooms.partition(ship, WIDE, HOLD, LOW, LOWC, [slide_door("door_engine", ("engine_room", "hold"), airtight=True)], mats=MM)
    rooms.partition(ship, WIDE, LOBBY, LOW, LOWC, [slide_door("door_hold", ("hold", "lobby"), w=2.7, h=2.25, airtight=True, stripe=V.LINEP)], mats=MM)
    rooms.partition(ship, NARROW, FRONT, LOW, LOWC, mats=MM)

    # ---- engine room: the thrust chamber through the aft wall, four parts down each side
    ch = P.lathe([(.62, 0), (1.02, .25), (1.06, 1.6), (.86, 2.1), (.30, 2.45), (.05, 2.5)], [pal(c, .34, .85) for c in ("#8C8D8C", "#6D7F94", "#5C5C8C", "#7D5870", "#9A6652")], 40)
    ins.join(ch.moved(chain(T(0, y(ENGINE)+.05, -2.36), rot("x", -90))))
    for q in (.5, 1.0, 1.45):
        ins.join(P.lathe([(1.05, -.05), (1.13, -.04), (1.13, .04), (1.05, .05)], V.TITAN, 40).moved(chain(T(0, y(ENGINE)+q, -2.36), rot("x", -90))))
    ship.solid((0, y(ENGINE)+1.3, -2.4), (2.3, 2.6, 2.2), kind="furniture")
    if fine():
        for k in range(10):
            a = math.pi*(k+.5)/10
            ins.join(P.tube([(1.0*math.cos(a), y(ENGINE)+1.9, -2.36+1.0*math.sin(a)), (.8*math.cos(a), y(ENGINE)+2.55, -2.36+.8*math.sin(a)),
                             (.15*math.cos(a), y(ENGINE)+2.6, -2.36+.15*math.sin(a))], .04, COPPER if k % 2 else STEEL, 8, .2))
        for sg in (1, -1):
            ins.join(P.tube([(sg*.7, y(ENGINE)+1.2, -1.45), (sg*2.1, y(ENGINE)+1.2, -1.3), (sg*2.1, y(HOLD)-.1, -1.3)], .11, "foil", 14, .4))
            ins.join(V.cables([(sg*1.6, y(ENGINE)+.1, -1.17), (sg*1.6, y(HOLD)-.1, -1.17)], 4, .025, .07, (1, 0, 0)))
    for k, (r, l) in enumerate((("reactor", "cooler"), ("long_drive", "shield"), ("engines", "tanks"), ("scanner", "air_plant"))):
        for use, sg in ((r, 1), (l, -1)):
            V.unit(ship, use, (sg*3.38, y(15.0+2.75*k), LOW+.02), (-sg, 0, 0), 2.1, 1.95, 1.05)
    V.fuses(ship, (2.2, y(HOLD)-.07, -2.0), (0, -1, 0))
    ins.join(P.extinguisher().at(1.2, y(HOLD)-.14, -2.6))
    for k, s in enumerate((17.5, 22.5)):
        V.lamp(ship, f"light_engine_{k+1}", (0, y(s), LOWC), 3.2, 5.0, 10, width=.12)
    ship.term("term_engine_panel", (-2.2, y(HOLD)-.12, -2.1), "engineer", (0, -1, 0))
    ins.join(P.box(1.1, .1, .8, V.COMP, .015, (-2.2, y(HOLD)-.11, -2.1)))
    scr = V.screen(ship, "screen_engine", (-2.2, y(HOLD)-.20, -2.0), .72, .42, 0)
    eng = pal("#2A2928", .9)
    ins.join(P.seat(V.TITAN, eng, eng).turned("z", 0).at(-2.2, y(HOLD)-1.2, LOW))
    ship.solid((-2.2, y(HOLD)-1.25, LOW+.4), (.6, .7, .8), kind="furniture")
    ship.seat("seat_engineer", (-2.2, y(HOLD)-1.2, LOW+.52), (-2.2, y(HOLD)-1.15, LOW+1.25), "engineer")

    # ---- hold: four files of crates, two high, with a road down the middle
    n = 16
    for sx in (-4.25, -2.85, 2.85, 4.25):
        ins.join(P.box(.05, 22.8, .012, V.LINEP, 0, (sx-.68, y(38), LOW+.006))).join(P.box(.05, 22.8, .012, V.LINEP, 0, (sx+.68, y(38), LOW+.006)))
        for k in range(n):
            for z in (0, 1.17):
                ship.crate_slot((sx, y(27.4+1.41*k), LOW+z))
    if detail() < 1:
        for k in range(0, n+1, 2):
            for sg in (1, -1):
                ins.join(P.box(2.9, .05, .014, V.TITAN, 0, (sg*3.55, y(26.7+1.41*k), LOW+.007)))
                ins.join(P.box(.07, .10, LOWC-LOW, V.TITAN, .01, (sg*4.94, y(26.7+1.41*k), (LOW+LOWC)/2)))
        for sg in (1, -1):
            for z in (-2.7, -1.75):
                ins.join(P.rod((sg*4.88, y(26.3), z), (sg*4.88, y(49.7), z), .025, V.ORANGE))
            ins.join(P.box(.16, 23, .16, V.TITAN, .02, (sg*1.9, y(38), LOWC-.09)))      # hoist rails
        ins.join(P.box(4.0, .3, .16, pal(V.LINE, .5), .03, (0, y(46.5), LOWC-.26)))
        ins.join(P.box(.5, .5, .3, DARK, .04, (.6, y(46.5), LOWC-.32)))
    for k, s in enumerate((29.5, 35, 41, 46.5)):
        V.lamp(ship, f"light_hold_{k+1}", (0, y(s), LOWC), 3.0, 5.0, 11, width=.14)
    ship.term("term_cargo", (1.75, y(LOBBY)-.12, -2.1), "cargo", (0, -1, 0))
    ins.join(P.box(.4, .08, .5, V.COMP, .015, (1.75, y(LOBBY)-.10, -2.1))).join(P.box(.05, .03, .05, "lightgreen", .004, (1.75, y(LOBBY)-.15, -2.0)))

    # ---- boarding lobby: ramp ahead, a stair each side
    rise, r0, r1 = UP-LOW, 51.0, 55.2
    ang = math.degrees(math.atan2(rise, r1-r0))
    for sg in (1, -1):
        ins.join(P.steps(rise, r1-r0, 1.2, 14, "grate", V.COMP, False).at(sg*2.5, y(r0), LOW))
        L = math.hypot(rise, r1-r0)
        nrm = np.array([0, -math.sin(math.radians(ang)), math.cos(math.radians(ang))])
        ship.solid(tuple(np.array([sg*2.5, y((r0+r1)/2), (UP+LOW)/2])-nrm*.06), (1.24, L, .12), rot("x", ang), "ramp")
        if detail() < 2:
            for x in (sg*2.5-.62, sg*2.5+.62):
                ins.join(P.tube([(x, y(r0), LOW+.1), (x, y(r0), LOW+.95), (x, y(r1), UP+.95), (x, y(r1), UP+.02)], .022, V.ORANGE, 8, .12))
        g = sg*(RAMP[2]+.08)                                            # guard rails beside the ramp opening
        ins.join(P.rail([(g, y(56.3), LOW+1.0), (g, y(58.3), LOW+1.0), (g, y(60.3), LOW+1.0), (g, y(62.3), LOW+1.0)], .022, V.ORANGE, True, LOW))
        ship.solid((g, y(59.3), LOW+.5), (.05, 6.0, 1.0), kind="rail")
        for s in (57.3, 59.3, 61.3):                                    # fold-down benches
            ins.join(P.box(.42, 1.6, .06, pal("#2A2928", .9), .02, (sg*3.17, y(s), LOW+.48))).join(P.box(.05, 1.6, .5, pal("#2A2928", .9), .02, (sg*3.35, y(s), LOW+.85)))
        ship.solid((sg*3.18, y(59.3), LOW+.25), (.44, 5.7, .5), kind="furniture")
    ins.join(P.rail([(-1.58, y(62.35), LOW+1.0), (0, y(62.35), LOW+1.0), (1.58, y(62.35), LOW+1.0)], .022, V.ORANGE, True, LOW))
    ship.solid((0, y(62.35), LOW+.5), (3.2, .05, 1.0), kind="rail")
    ins.join(P.box(2.4, .02, .44, V.PALE, .004, (0, y(FRONT)-.07, -1.65))).join(P.box(2.4, .024, .06, V.REDP, 0, (0, y(FRONT)-.075, -1.84)))
    ship.term("term_ramp", (-1.7, y(LOBBY)+.12, -2.1), "doors", (0, 1, 0))
    ins.join(P.box(.22, .08, .34, DARK, .012, (-1.7, y(LOBBY)+.10, -2.1))).join(P.box(.05, .03, .05, "lightgreen", .004, (-1.7, y(LOBBY)+.15, -2.03)))
    ins.join(P.extinguisher().turned("z", 180).at(1.75, y(LOBBY)+.14, -2.7))
    for k, s in enumerate((53, 59)):
        V.lamp(ship, f"light_lobby_{k+1}", (0, y(s), LOWC), 3.4, 5.0, 10, width=.14)


# ---------------------------------------------------------------- upper deck
PAD, PIPE = pal("#2F2E2D", .95), pal(V.RED, .8)


def bench_seat():
    """A ferry seat on a floor rail, facing +Y: shell, two pads, a red head strip. Kept cheap."""
    m = P.box(.50, .38, .10, PAD, .03, (0, -.01, .43))
    m.join(P.box(.50, .05, .84, "composite", 0).turned("x", 9).at(0, -.29, .82))
    m.join(P.box(.46, .07, .62, PAD, .03).turned("x", 9).at(0, -.235, .78))
    m.join(P.box(.40, .075, .15, PIPE, .03).turned("x", 9).at(0, -.30, 1.17))
    m.join(P.box(.05, .34, .36, V.TITAN, 0, (0, -.02, .20)))
    for sg in (-1, 1):
        m.join(P.box(.04, .36, .04, V.TITAN, 0, (sg*.275, -.02, .64)))
    return m


def side_wall(ship, x, s0, s1, z0, z1, doors=(), thick=.08):
    """Wall along the ship at x, with sliding doors: (name, s, width, height, joins)."""
    ins, a = ship.inside, s0
    for name, s, w, h, joins in sorted(doors, key=lambda d: d[1]):
        for p, q, lo, hi in ((a, s-w/2, z0, z1), (s-w/2, s+w/2, z0+h, z1)):
            ins.join(P.box(thick, q-p, hi-lo, "composite", 0, (x, y((p+q)/2), (lo+hi)/2)))
            ship.solid((x, y((p+q)/2), (lo+hi)/2), (thick, q-p, hi-lo))
        ins.join(P.door_frame(w, h, thick+.06, V.TITAN, .06).turned("z", 90).at(x, y(s), z0))
        leaf = ship.part(name, (x, y(s), z0), where="inside")
        leaf.join(P.door_leaf(w-.01, h-.01, thick=.04, port=False).turned("z", 90))
        ship.moves(leaf, name, slide=w*.98, axis="y")
        ship.door(name, (x, y(s), z0), (w, h), joins)
        ship.solid((x, y(s), z0+h/2), (.04, w, h), door=name)
        a = s+w/2
    ins.join(P.box(thick, s1-a, z1-z0, "composite", 0, (x, y((a+s1)/2), (z0+z1)/2)))
    ship.solid((x, y((a+s1)/2), (z0+z1)/2), (thick, s1-a, z1-z0))


def windows(ship, skin, s0, s1):
    """Cuts the windows between s0 and s1 and returns the holes for the lining. Far off they are only paint."""
    got = []
    for s in WINDOWS:
        if not s0 < s < s1:
            continue
        for a, b in (WQ, (1-WQ[1], 1-WQ[0])):
            hole = (s-WW/2, s+WW/2, a, b)
            got.append(hole)
            if not fine():
                continue
            skin.cut(*hole)
            o = ship.outside
            o.join(HULL.skin([hole[0], hole[1]], [a, b], "glass", None, out=-.03))
            o.join(HULL.skin([hole[0], hole[1]], [a, b], "glass", None, out=-.05).flipped())
            o.join(HULL.jamb(*hole, .16, V.TITAN, 1.0))
            e, eq = .035, .035/HULL.perimeter(s)
            for f in ((s-WW/2-e, s-WW/2, a-eq, b+eq), (s+WW/2, s+WW/2+e, a-eq, b+eq), (s-WW/2, s+WW/2, a-eq, a), (s-WW/2, s+WW/2, b, b+eq)):
                o.join(HULL.skin(list(f[:2]), list(np.linspace(*f[2:], 5 if f[3]-f[2] > 2*eq else 2)), V.TITAN, None, out=.02))
    return got


def upper(ship, skin):
    ins = ship.inside
    def room(name, label, a, b, **k):
        rooms.room(ship, HULL, name, label, a, b, UP, UPC, 1, holes=windows(ship, skin, a, b), **{**WALLS, "ceil_mat": "lining", **k})
        V.coves(ship, HULL, a, b, UP, UPC)
        for s in np.arange(a+1.4, b-.5, 2.3):
            ins.join(V.hoop(HULL, s, UP, UPC-.02, r=.045))
    room("bar", "Bar", BAR, WASH)
    room("washrooms", "Washrooms", WASH, CABIN)
    room("cabin", "Passenger cabin", CABIN, HALL)
    room("crew", "Crew quarters", CREW, COCKPIT)
    rooms.partition(ship, HULL, BAR, UP, UPC, mats=MM)
    rooms.partition(ship, HULL, WASH, UP, UPC, [slide_door("door_bar", ("bar", "washrooms"), w=1.3)], mats=MM)
    rooms.partition(ship, HULL, CABIN, UP, UPC, [slide_door("door_wash", ("washrooms", "cabin"), w=1.3)], mats=MM)
    rooms.partition(ship, HULL, HALL, UP, UPC, [slide_door("door_cabin_left", ("cabin", "hall"), x=-1.5, w=1.2, airtight=True, slide=1),
                                                slide_door("door_cabin_right", ("cabin", "hall"), x=1.5, w=1.2, airtight=True, slide=-1)], mats=MM)
    rooms.partition(ship, HULL, CREW, UP, UPC, [slide_door("door_crew", ("hall", "crew"), w=1.0, airtight=True)], mats=MM)

    # ---- cabin: nine across, two aisles, bags along the walls
    seat = bench_seat()
    row = Mesh()
    for x in (-.6, 0, .6):
        row.join(seat, T(x, 0, 0))
    for k, s in enumerate(ROWS):
        for j, x in enumerate((-3.0, 0, 3.0)):
            ins.join(row, T(x, y(s), UP))
            ship.solid((x, y(s)-.13, UP+.5), (1.84, .46, 1.0), kind="furniture")
            for i, dx in enumerate((-.6, 0, .6)):
                ship.seat(f"seat_{k+1}{'ABCDEFGHJ'[j*3+i]}", (x+dx, y(s), UP+.50), (x+dx, y(s)+.05, UP+1.22), "passenger")
    mid, length = y((CABIN+HALL)/2), HALL-CABIN-.4
    for sg in (1, -1):
        for x in (sg*2.4, sg*3.6):
            ins.join(P.box(.06, length, .015, V.TITAN, 0, (x, mid, UP+.008)))
        ins.join(P.box(.85, length, .42, "composite", .02, (sg*4.62, mid, UP+.21)))
        ship.solid((sg*4.75, mid, UP+.21), (1.1, length, .42), kind="furniture")
        ins.join(P.box(1.25, length, .34, "composite", .04, (sg*3.1, mid, UPC-.18)))
        ins.join(P.rod((sg*2.42, mid-length/2, UPC-.36), (sg*2.42, mid+length/2, UPC-.36), .02, V.ORANGE))
        ins.join(P.box(.05, length, .012, V.LINEP, 0, (sg*1.02, mid, UP+.007))).join(P.box(.05, length, .012, V.LINEP, 0, (sg*2.0, mid, UP+.007)))
        if fine():
            for s in np.arange(CABIN+1, HALL-.5, 1.15):
                ins.join(P.box(.02, .22, .05, V.ORANGE, .008, (sg*2.465, y(s), UPC-.16)))
    for k, s in enumerate((30, 35.6, 41.2, 46.8)):                      # a strip over each aisle, one real light between them
        for x in (-1.5, 1.5):
            ins.join(P.strip_light(4.8, .14).at(x, y(s), UPC))
        ship.lamp(f"light_cabin_{k+1}", (0, y(s), UPC-.15), "#EEF3FF", 6.0, 11)
    for a, b in ((BAR+.1, WASH-.1), (CABIN+.1, HALL-.1), (CREW+.1, COCKPIT-.1)):   # red line under the windows
        ss = HULL.lines(1.2, (), a, b)
        for q in ((WQ[0]-.012, WQ[0]-.008), (1-WQ[0]+.008, 1-WQ[0]+.012)):
            ins.join(HULL.skin(ss, list(q), V.REDP, None, out=-.155).flipped())
    V.screen(ship, "screen_cabin", (0, y(HALL)-.09, 1.15), 1.6, .8, 0)

    # ---- washrooms: two each side of a passage
    for sg, side in ((1, "right"), (-1, "left")):
        name = f"wash_{side}"
        side_wall(ship, sg*1.3, WASH+.05, CABIN-.05, UP, UPC, [(f"door_{name}", 25.6, .9, 2.0, ("washrooms", name))])
        ship.room(name, "Washroom", (min(sg*1.4, sg*4.6), y(WASH), UP), (max(sg*1.4, sg*4.6), y(CABIN), UPC), 1)
        ship.data["rooms"].insert(0, ship.data["rooms"].pop())      # first, because it stands inside another room
        ins.join(P.box(.55, 2.2, .06, V.PALE, .02, (sg*4.55, y(26.0), UP+.85))).join(P.box(.45, 2.1, .8, "composite", .01, (sg*4.62, y(26.0), UP+.42)))
        ship.solid((sg*4.7, y(26.0), UP+.45), (.85, 2.3, .9), kind="furniture")
        ship.term(f"term_wash_{side}", (sg*4.3, y(26.0), UP+.9), "wash", (-sg, 0, 0))
        for x in (2.5, 3.5):                                            # pans against the forward wall
            ins.join(P.box(.42, .5, .42, V.PALE, .08, (sg*x, y(CABIN)-.36, UP+.21))).join(P.box(.42, .1, .5, V.PALE, .03, (sg*x, y(CABIN)-.12, UP+.6)))
            ins.join(P.box(.44, .46, .03, DARK, .01, (sg*x, y(CABIN)-.38, UP+.435)))
        for x in (3.0, 4.0):                                            # screens between them
            ins.join(P.box(.04, .95, 1.7, "lining", .008, (sg*x, y(CABIN)-.53, UP+1.0)))
        ship.solid((sg*3.0, y(CABIN)-.35, UP+.3), (1.5, .6, .6), kind="furniture")
        if fine():
            ins.join(V.pull((sg*2.96, y(CABIN)-.6, UP+.8), "y", (-sg, 0, 0), .4))
            for s in (25.4, 26.6):
                ins.join(P.cyl(.15, .02, "bare", 20).at(sg*4.5, y(s), UP+.882)).join(P.tube([(sg*4.72, y(s), UP+.88), (sg*4.72, y(s), UP+1.08), (sg*4.58, y(s), UP+1.08)], .014, STEEL, 8, .05))
        V.lamp(ship, f"light_wash_{side}", (sg*2.9, y(26.0), UPC), 1.0, 2.8, 5)
    V.lamp(ship, "light_wash_passage", (0, y(26), UPC), 1.6, 2.2, 5)

    # ---- bar: a long counter, stools bolted to the deck, benches at the windows
    ins.join(P.box(6.4, .62, 1.02, "composite", .02, (0, y(19.2), UP+.51))).join(P.box(6.6, .74, .05, V.TITAN, .012, (0, y(19.2), UP+1.045)))
    ins.join(P.box(6.4, .012, .10, V.LINEP, 0, (0, y(19.52), UP+.75)))
    ship.solid((0, y(19.2), UP+.53), (6.6, .74, 1.06), kind="furniture")
    ins.join(P.box(6.0, .34, .05, "composite", .01, (0, y(17.8), UP+1.2))).join(P.box(6.0, .34, .05, "composite", .01, (0, y(17.8), UP+1.65)))
    ins.join(P.box(6.0, .42, .9, "composite", .02, (0, y(17.82), UP+.45)))
    ship.solid((0, y(17.8), UP+.9), (6.0, .46, 1.8), kind="furniture")
    ship.term("term_bar", (0, y(19.6), UP+1.05), "kitchen", (0, 1, 0))
    if fine():
        rng = np.random.default_rng(12)
        for z in (1.225, 1.675):
            for x in np.arange(-2.8, 2.9, .19):
                h, c = rng.uniform(.14, .26), ("#7A2A20", "#C79A45", "#CFCBC2", "#3D5A4E", "#4F565A")[rng.integers(5)]
                ins.join(P.cyl(.035, h, pal(c, .3), 8, r2=.03).at(x, y(17.8), UP+z))
        for x in (-2.4, 2.4):
            ins.join(P.box(.5, .4, .42, "bare", .04, (x, y(19.05), UP+1.28))).join(P.box(.3, .02, .06, V.ORANGE, .005, (x, y(19.26), UP+1.4)))
    for x in np.linspace(-2.7, 2.7, 7):
        ins.join(P.cyl(.19, .07, PIPE, 16, bevel=.015).at(x, y(20.05), UP+.70)).join(P.cyl(.035, .7, V.TITAN, 10).at(x, y(20.05), UP)).join(P.cyl(.16, .02, V.TITAN, 14).at(x, y(20.05), UP))
        ship.solid((x, y(20.05), UP+.38), (.34, .34, .76), kind="furniture")
    for sg in (1, -1):
        for s in (21.6, 23.4):
            ins.join(P.box(1.3, .7, .05, V.TITAN, .012, (sg*3.9, y(s), UP+.74))).join(P.cyl(.05, .72, V.TITAN, 10).at(sg*3.9, y(s), UP))
            ship.solid((sg*3.9, y(s), UP+.4), (1.3, .7, .76), kind="furniture")
        ins.join(P.box(.5, 4.2, .46, PAD, .03, (sg*4.85, y(22.4), UP+.24)))
        ship.solid((sg*4.95, y(22.4), UP+.25), (.7, 4.2, .5), kind="furniture")
    V.lamp(ship, "light_bar_aft", (0, y(19.6), UPC), 4.5, 4.5, 8, across=True, width=.16, color="#FFE2B8")
    V.lamp(ship, "light_bar", (0, y(22.6), UPC), 2.4, 4.0, 8, width=.16)

    # ---- stair hall, over the lobby: two stairwells with rails
    a, b, w0, w1 = 51.1, 55.2, 1.86, 3.14
    for sg in (1, -1):
        xs = (0, 9) if sg > 0 else (-9, 0)
        hole = (a, b, w0, w1) if sg > 0 else (a, b, -w1, -w0)
        ins.join(rooms.floor(HULL, HALL, CREW, UP, .11, "deck", True, hole, xs=xs))
        X0, X1 = (0, 5.9) if sg > 0 else (-5.9, 0)
        rooms.sheet(ship, (X0, y(HALL)), (X1, y(CREW)), UP-.06, .12, "floor", ((hole[2], y(a)), (hole[3], y(b))))
        for x in (w0-.06, w1+.06):
            ins.join(P.rail([(sg*x, y(s), UP+1.0) for s in (a, 52.5, 53.9, b)], .022, V.ORANGE, True, UP))
            ship.solid((sg*x, y((a+b)/2), UP+.5), (.05, b-a, 1.0), kind="rail")
        ins.join(P.rail([(sg*(w0-.06), y(a)-.04, UP+1.0), (sg*(w1+.06), y(a)-.04, UP+1.0)], .022, V.ORANGE, True, UP))
        ship.solid((sg*2.5, y(a)-.04, UP+.5), (w1-w0, .05, 1.0), kind="rail")
        for x in (w0, w1):
            ins.join(P.box(.02, b-a, .42, V.TITAN, 0, (sg*x, y((a+b)/2), UP-.2)))
        for s in (a, b):
            ins.join(P.box(w1-w0, .02, .42, V.TITAN, 0, (sg*2.5, y(s), UP-.2)))
    ins.join(rooms.floor(HULL, HALL, CREW, UPC, .11, "lining", False))
    hw = windows(ship, skin, HALL, CREW)
    ins.join(rooms.lining(HULL, HALL, CREW, UP, UPC, .14, "composite", holes=hw))
    # The hull leans in, so one box as high as the hall would stand a metre inside its lower half.
    for k, (low, high) in enumerate(((5.42, 4.95), (5.38, 4.89), (5.32, 4.82))):
        for sg in (1, -1):
            ship.solid((sg*low, y(HALL+1.25+2.5*k), UP+.45), (.3, 2.5, .9))
            ship.solid((sg*high, y(HALL+1.25+2.5*k), (UP+.9+UPC)/2), (.3, 2.5, UPC-UP-.9))
    V.coves(ship, HULL, HALL, CREW, UP, UPC)
    ship.room("hall", "Stair hall", (-5.2, y(HALL), UP), (5.2, y(CREW), UPC), 1)
    for k, s in enumerate((52, 56)):
        V.lamp(ship, f"light_hall_{k+1}", (0, y(s), UPC), 2.0, 4.5, 9, width=.16)
    ins.join(P.box(1.2, .5, 1.0, "composite", .02, (0, y(52.6), UP+.5))).join(P.box(1.3, .6, .04, V.TITAN, .01, (0, y(52.6), UP+1.02)))    # purser's desk
    ship.solid((0, y(52.6), UP+.5), (1.3, .6, 1.04), kind="furniture")
    ship.term("term_purser", (0, y(52.95), UP+1.05), "passengers", (0, 1, 0))

    # ---- crew quarters: four bunks to port, lockers, table and tap to starboard
    x = -4.15
    for s in (58.9, 61.6):
        for z in (UP+.45, UP+1.45):
            ins.join(V.bunk(2.0, .8).at(x, y(s), z))
        ins.join(P.box(.8, 2.05, .40, "composite", .01, (x, y(s), UP+.2)))
        for dy in (-1.06, 1.06):
            ins.join(P.box(.84, .04, 2.0, "composite", .006, (x, y(s)+dy, UP+1.0)))
        ins.join(P.ladder(1.4, .34, V.ORANGE).turned("z", 90).at(x+.46, y(s)-.75, UP))
        ship.solid((x-.1, y(s), UP+1.0), (1.05, 2.1, 2.0), kind="furniture")
        ship.term(f"term_bunk_{1 if s < 60 else 2}", (x+.45, y(s), UP+.6), "bunk", (1, 0, 0))
    for k, s in enumerate((58.2, 58.85)):
        V.suit_locker(ship, (4.25, y(s), UP+.02), (-1, 0, 0), .62, 1.8, .5)
    ship.term("term_suit", (3.7, y(58.5), .3), "suit", (-1, 0, 0))
    ins.join(P.box(.6, 2.4, .9, "composite", .015, (3.85, y(61.9), UP+.45))).join(P.box(.66, 2.44, .04, V.TITAN, .01, (3.84, y(61.9), UP+.92)))
    ship.solid((3.95, y(61.9), UP+.47), (.9, 2.44, .94), kind="furniture")
    ins.join(P.box(.8, 1.3, .05, V.TITAN, .012, (1.9, y(61.4), UP+.74))).join(P.cyl(.05, .72, V.TITAN, 10).at(1.9, y(61.4), UP))
    ship.solid((1.9, y(61.4), UP+.4), (.8, 1.3, .76), kind="furniture")
    for dy in (-.95, .95):
        ins.join(P.cyl(.19, .07, PIPE, 16, bevel=.015).at(1.9, y(61.4)+dy, UP+.42)).join(P.cyl(.035, .42, V.TITAN, 10).at(1.9, y(61.4)+dy, UP))
    ship.term("term_galley", (3.5, y(61.6), UP+.95), "kitchen", (-1, 0, 0))
    if fine():
        for s in (61.1, 61.25, 61.4):
            ins.join(P.lathe([(.035, 0), (.04, .09), (.036, .09), (.032, .01)], V.REDP, 12, True).at(3.85, y(s), UP+.94))
        ins.join(P.lathe([(.075, 0), (.08, .02), (.07, .16), (.03, .19), (.02, .21)], STEEL, 18, True, True).at(3.85, y(61.9), UP+.94))
        ins.join(P.box(.05, .5, .36, V.PALE, .02, (4.05, y(62.6), UP+1.5))).join(P.box(.012, .2, .05, V.REDP, 0, (4.018, y(62.6), UP+1.5))).join(P.box(.012, .05, .2, V.REDP, 0, (4.018, y(62.6), UP+1.5)))
    V.lamp(ship, "light_crew", (0, y(60.5), UPC), 2.4, 4.5, 8, width=.14)


# ---------------------------------------------------------------- cockpit
def cockpit(ship, skin):
    ins = ship.inside
    a, step, b = COCKPIT, 64.9, DASH
    rooms.partition(ship, HULL, a, UP, UPC, [slide_door("door_cockpit", ("crew", "cockpit"), w=.95, airtight=True)], mats=MM)
    ship.room("cockpit", "Cockpit", (-3.0, y(a), UP), (3.0, y(b), UPC), 1)
    ins.join(rooms.floor(HULL, a, step, UP, .11, "deck")).join(rooms.floor(HULL, step, b, FLIGHT, .11, "deck"))
    rooms.sheet(ship, (-5, y(a)), (5, y(step)), UP-.06, .12)
    rooms.sheet(ship, (-5, y(step)), (5, y(b)), FLIGHT-.06, .12)
    ins.join(rooms.wall(HULL, step, UP, FLIGHT, .11, "composite", forward=False, rows=1))
    ins.join(P.box(1.4, .36, .20, V.TITAN, .01, (0, y(step)-.18, UP+.10))).join(P.box(1.4, .04, .012, V.LINEP, 0, (0, y(step)-.33, UP+.206)))
    ship.solid((0, y(step)-.18, UP+.1), (1.4, .36, .2), kind="floor")
    ins.join(P.box(1.4, .04, .012, V.LINEP, 0, (0, y(step)+.03, FLIGHT+.006)))
    ins.join(rooms.floor(HULL, b-.1, CANOPY[1]-.01, -.25, .08, "composite", step=.5))         # shelf under the front glass
    V.nose_wall(ship, HULL, CANOPY[1]-.02, -.3, .06)
    s = HULL.lines(.7, (CANOPY[0],), a, b)
    qa, qb = Q(67, UP), Q(67, UP, True)
    back = [v for v in s if v <= CANOPY[0]]
    ins.join(HULL.skin(back, list(np.linspace(qa, qb, 27)), "composite", None, out=-.14).flipped())
    front = [v for v in s if v >= CANOPY[0]]
    for q0, q1 in ((qa, CANOPY[2]), (CANOPY[3], qb)):
        ins.join(HULL.skin(front, list(np.linspace(q0, q1, 6)), "composite", None, out=-.14).flipped())
        q = CANOPY[2] if q0 == qa else CANOPY[3]                        # sill between wall and glass
        v = [HULL.point(k, q, o) for k in front for o in (-.02, -.15)]
        f = [(i*2, i*2+1, i*2+3, i*2+2) for i in range(len(front)-1)]
        ins.join(Mesh().add(v, f+[k[::-1] for k in f], V.TITAN))
    ring = [HULL.point(CANOPY[0], q, -.12) for q in np.linspace(CANOPY[2], CANOPY[3], 24)]
    ins.join(P.tube(ring, .08, V.TITAN, 8))
    V.side_solids(ship, HULL, a, b, UP, 1.0, .14, 1.6)
    rooms.partition(ship, HULL, b, FLIGHT-.4, .40, mats=MM)
    for k in (64.6, 66.1):
        ins.join(P.tube([HULL.point(k, q, -.17) for q in np.linspace(qa, qb, 25)], .045, V.TITAN, 8))

    # one pilot, dead centre and well forward
    ys, up = y(68.9), .74
    ins.join(P.box(.56, .8, up, "composite", .015, (0, ys-.04, FLIGHT+up/2)))
    ins.join(V.tub_seat().at(0, ys, FLIGHT+up))
    ship.solid((0, ys-.1, FLIGHT+.45), (.6, .95, .9), kind="furniture")
    ship.seat("seat_pilot", (0, ys, FLIGHT+up+.36), (0, ys+.02, FLIGHT+up+1.12), "pilot")
    V.cockpit_controls(ship, 0, ys, FLIGHT+up-.12, .39)
    DZ = .42                                                            # the dash rises with the seat
    d = y(70.55)
    ins.join(P.box(3.6, .75, .06, pal("#262524", .95), .025).turned("x", -5).at(0, d+.28, .34+DZ))
    ins.join(P.box(3.5, .08, .66+DZ, "composite", .01, (0, d+.10, DZ/2)))
    ship.solid((0, d+.3, FLIGHT+.35), (3.6, .8, .7), kind="furniture")
    V.screen(ship, "screen_main", (0, d-.02, .06+DZ), .80, .40, 12)
    V.screen(ship, "screen_map", (-1.05, d-.02, .06+DZ), .60, .36, 12)
    V.screen(ship, "screen_load", (1.05, d-.02, .06+DZ), .60, .36, 12)
    for k, (x, use) in enumerate(((-.62, "gear"), (-.52, "lights"), (.52, "mode"), (.62, "panels"))):
        ins.join(P.box(.05, .03, .05, ("lightgreen", "lightgreen", "lightamber", V.ORANGE)[k], .006, (x, d-.0, .10+DZ)))
        ship.term(f"term_{use}", (x, d-.03, .10+DZ), use, (0, -1, 0), 1.6)
    for sg in (1, -1):
        ins.join(P.box(.13, .03, .2, V.TITAN, .008).turned("x", 25).at(sg*.14, d-.12, FLIGHT+.22))
    # navigator to port, scanner to starboard, a step behind
    for sg, role, name in ((-1, "navigator", "seat_navigator"), (1, "scanner", "seat_scanner")):
        x, yy = sg*1.75, y(67.0)
        ins.join(P.seat(V.TITAN, PAD, PIPE).at(x, yy, FLIGHT))
        ship.solid((x, yy-.05, FLIGHT+.4), (.6, .65, .8), kind="furniture")
        ship.seat(name, (x, yy, FLIGHT+.52), (x, yy+.05, FLIGHT+1.25), role)
        ins.join(P.box(1.3, .5, .72, "composite", .02, (x, yy+1.05, FLIGHT+.36)))
        ship.solid((x, yy+1.05, FLIGHT+.4), (1.3, .5, .8), kind="furniture")
        V.screen(ship, f"screen_{role}", (x, yy+.92, FLIGHT+.98), .70, .40, 14)
        ins.join(P.box(.76, .20, .10, "composite", .01, (x, yy+1.02, FLIGHT+.75)))
        if fine():
            for k in range(8):
                ins.join(P.box(.05, .05, .02, V.PALE if k % 3 else V.ORANGE, .004, (x-.42+.12*k, yy+.88, FLIGHT+.73)))
    ins.join(P.extinguisher().turned("z", 180).at(1.0, y(a)+.14, UP+.7))
    if fine():
        for sg in (1, -1):
            p = HULL.point(69.6, CANOPY[2] if sg > 0 else CANOPY[3], -.18)
            ins.join(V.pull(p, "y", (-sg, 0, 0), .4))
            ins.join(V.cables([(sg*.7, y(a)+.1, 1.95), (sg*.7, y(67.3), 1.95)], 4, .02, .055, (1, 0, 0)))
    ins.join(P.strip_light(1.6, .10).at(0, y(65.3), 2.12))
    ship.lamp("light_cockpit", (0, y(65.5), 1.9), "#EEF3FF", 3.5, 8)
