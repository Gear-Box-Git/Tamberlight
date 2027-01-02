"""Halloran Volt Relay: a 30 m courier. A long thin nose, a fat waist round the long drive, cranked
wings with a tank pod at each elbow, and one tall fin."""
import functools
import numpy as np
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, fittings as F, parts as K, prims as P, rooms, rot, set_round
from shipkit.mats import BLACK, DARK, STEEL, pal
from arc_44 import fitout as R, volt as V

LENGTH, ORIGIN, GROUND = 30.0, 13.0, -3.0
FLOOR, CEIL, STEP = -1.2, 1.1, -.82                                     # STEP: the raised cockpit floor
TAIL, BAY, HOLD, CABIN, COCKPIT, DASH = 2.6, 4.9, 10.1, 14.1, 19.4, 21.95
y = lambda s: s-ORIGIN

HULL = Hull([(TAIL, 1.62, -1.42, 1.72, .15, 2, 2), (3.8, 2.30, -1.55, 1.76, .05, 2.2, 6.5), (5.2, 2.50, -1.55, 1.82, 0, 2.3, 7),
             (8.8, 2.50, -1.55, 1.80, 0, 2.3, 8), (10.6, 2.18, -1.55, 1.50, -.1, 2.6, 8), (13.5, 2.12, -1.55, 1.46, -.15, 2.6, 8),
             (17, 2.10, -1.55, 1.50, -.2, 2.5, 8), (18.7, 2.06, -1.55, 1.58, -.25, 2.4, 8), (20.0, 1.84, -1.53, 1.54, -.3, 2.2, 6),
             (21.3, 1.52, -1.49, 1.14, -.36, 2.1, 5), (22.6, 1.22, -1.44, .54, -.42, 2.05, 4), (24.7, .84, -1.36, .02, -.56, 2, 3.2),
             (27, .48, -1.24, -.48, -.80, 2, 2.4), (29.2, .10, -1.10, -.92, -1.01, 2, 2)], ORIGIN, round_nose=.1)
Q = HULL.q_at

ENTRY = (15.0, 15.95, Q(15.5, FLOOR), Q(15.5, 1.0))
CARGO = (11.0, 13.0, Q(12, 1.0, True), Q(12, FLOOR, True))
CANOPY = (19.75, 23.4, Q(21.0, .20), Q(21.0, .20, True))
SPINE = (10.6, 18.6, .474, .526)
ELBOW = 2.75
INNER = V.Blade([(0, y(10.7), y(2.9), .42), (.5, y(9.7), y(2.75), .38), (ELBOW, y(7.7), y(2.2), .24)], (1.95, -.70), 11)
_e = INNER.at(ELBOW, .5)
OUTER = V.Blade([(0, y(7.7), y(2.2), .24), (8.38-_e[0], y(3.7), y(1.8), .06)], (_e[0], _e[2]), -6)
FIN = V.Blade([(0, y(8.6), y(3.2), .20), (.7, y(6.7), y(2.9), .17), (2.05, y(4.0), y(1.9), .07)], (0, 1.45), 90, .05, 1.74)
IN_PANEL, OUT_PANELS = (.75, 2.35, .30, .72), [(.4, 1.75, .28, .70), (1.9, 3.3, .26, .68)]
LIFT_X, LIFT_S = 1.44, (ORIGIN-5.4, ORIGIN+5.4)


SEAMS = [3.7, 5.2, 7.2, 9.2, 10.55, 13.4, 14.8, 16.05, 17.75, 19.5]
PATCH = (16.2, 17.6, -.55, .75)


@functools.cache
def paint():
    at = Atlas(4096, 3072, V.WHITE, rough=.45, seed=8)
    at.px_per_m = 80
    hull = V.region_for(at, HULL, 80, LENGTH)
    V.picture(hull, HULL, SEAMS, 25.4, PATCH)
    for s in (4.95, 9.25):                                              # yellow bands either side of the drive
        HULL.colour_area("paint:"+V.LINE, lambda q, z, s=s: q-s, lambda q, z, s=s: s+.12-q, lambda q, z: z+1.2)
    V.livery(HULL, 25.4, PATCH, .11, 5.2)
    uvs = []
    for blade, ribs, panels, lo, hi in ((INNER, (0, .4, 1.4, 2.5, 2.75), [IN_PANEL], 2.0, 10.9), (OUTER, (0, 1.82, 3.45, OUTER.span), OUT_PANELS, 1.6, 7.9)):
        star, left, uv = V.wing_uv(at, blade, 80, y(lo), y(hi))
        for reg, sg in ((star, 1), (left, -1)):
            V.paint_blade(reg, [sg*u for u in ribs], np.linspace(y(lo), y(hi), 6), [V.outline(blade, *p, sg) for p in panels])
        uvs.append(uv)
    lo, hi, S = y(1.7), y(8.8), FIN.span
    w, h = int((hi-lo)*80), int(S*80)
    fs, fp = at.region(w, h, a=(lo, hi), b=(0, S)), at.region(w, h, a=(-hi, -lo), b=(0, S))
    for reg in (fs, fp):
        V.paint_blade(reg, np.linspace(*reg.a, 5), (0, .7, 1.72, S))
    return at, hull, uvs, (lambda side, u, b: fs.uv(b, u) if side < 0 else fp.uv(-b, u))


def build():
    set_round(.65)
    ship = Ship("relay", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, uvs, fin_uv = paint()
    skin = V.Skin(ship, HULL, reg, .42, 104, SEAMS, V.ROWS, big=1.25)
    inside(ship, skin)
    outside(ship, skin, uvs, fin_uv)
    skin.close()
    R.weave(ship)
    V.turret(ship, HULL, "turret_1", (0, 1.5), "Lash", 4, "Halloran")
    return ship


def pod(r=.40, length=5.6):
    """Tank slung at the elbow of the wing, lying along Y with its middle on the origin."""
    a, b = -length/2, length/2
    p = [(.05, a), (r*.34, a+.12), (r*.62, a+.35), (r*.86, a+.85), (r, a+1.5), (r, b-1.7), (r*.93, b-1.2), (r*.8, b-.85), (r*.76, b-.75), (r*.62, b-.48), (r*.42, b-.25), (r*.22, b-.08), (.02, b)]
    m = P.lathe(p, [V.COMP]*7+[V.LINEP]+[V.PALE]*4, 44).moved(V.AFT)
    if detail() < 2:
        for k in (a+1.5, -.1, b-1.7):                                   # joints
            m.join(R.flanges(r, 20, .022, V.TITAN, .020).moved(chain(T(0, k, 0), V.AFT)))
    if fine():
        for k in (a+.85, b-1.2):
            w = r*(.86 if k < 0 else .93)
            m.join(P.lathe([(w+.0045, -.006), (w+.0045, .006)], V.GAP, 44).moved(chain(T(0, k, 0), V.AFT)))
        for sg in (-1, 1):                                              # filler cap each side
            c = chain(T(sg*r, .9, 0), rot("y", 90*sg))
            m.join(P.lathe([(.085, -.03), (.085, .008), (.075, .014), (.060, .014), (.058, .006), (.0, .006)], V.TITAN, 30), c).join(P.box(.09, .022, .012, V.ORANGE, .004, (0, 0, .011)), c)
            m.join(V.bolts(K.round_about(.068, 8, .013), .006, .003, DARK, False), c)
    return m


def outside(ship, skin, uvs, fin_uv):
    out = ship.outside
    out.join(V.nozzle(1.5, 4.0, .3, 7).moved(chain(T(0, y(0), .15), V.AFT)))
    ship.engine("engine_main", (0, y(0), .15), (0, -1, 0), 1.5)
    V.tail_end(ship, HULL, TAIL, .15, 1.5, 4.0)

    skin.glass(skin.cut(*CANOPY), (20.7,), .026)
    hole = skin.cut(*SPINE)
    out.join(HULL.jamb(*hole, .10, DARK)).join(HULL.skin(list(np.linspace(hole[0], hole[1], 9)), list(np.linspace(hole[2], hole[3], 5)), "darkmetal", None, out=-.10))
    if detail() < 2:
        top = lambda s, x: HULL.point(s, .5)[2]-.05-abs(x)*.05
        ss = [SPINE[0], *np.arange(11.1, 18.4, .5 if fine() else 1.5), SPINE[1]]
        for x, m, r in ((-.17, V.ORANGE, .024), (-.09, STEEL, .032), (0, V.ORANGE, .024), (.09, V.BRONZE, .032), (.17, V.ORANGE, .024)):
            out.join(V.pipe([(x, y(s), top(s, x)) for s in ss], r, m, 0))
        for s in np.arange(11.2, 18.5, 1.0):                            # saddles over the lines
            z = top(s, 0)+.038
            out.join(P.box(.46, .06, .014, V.TITAN, .004, (0, y(s), z)))
            for x in (-.215, -.13, -.045, .045, .13, .215):
                out.join(P.box(.016, .06, .08, V.TITAN, .004, (x, y(s), z-.04))).join(V.bolts([(x, y(s), z+.007)], .008, .006))
        skin.frame(SPINE, .03)
    # the drive waist: slots of foil round the drum, between the hoops
    for a, b in ((5.35, 6.05), (6.2, 6.9), (7.5, 8.2), (8.35, 9.05)):
        for q0, q1 in ((.355, .435), (.565, .645)):
            skin.vent(skin.cut(a, b, q0, q1), .06, 5)
    if detail() < 2:
        k = 71 if fine() else 21
        for s in (5.15, 7.2, 9.2):
            out.join(P.tube([HULL.point(s, q, .012) for q in np.linspace(.2, .8, k)], .032, V.TITAN, 12))
            for q in (.2, .8):                                          # each hoop ends in a bolted foot
                f = V.on_hull(HULL, s, q)
                out.join(P.box(.13, .11, .03, V.TITAN, .008, (0, 0, .013)), f).join(V.bolts([(a, b, .028) for a in (-.045, .045) for b in (-.035, .035)], .010, .008), f)

    legs(ship, skin)
    for i, s in enumerate(LIFT_S):
        for sg, side in ((1, "right"), (-1, "left")):
            word = ("aft", "fore")[i]
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.36)), V.q_below(HULL, s, sg*(LIFT_X+.36))))
            hole = skin.cut(s-.40, s+.40, *q)
            skin.well(hole, 1, top=-.47)                               # a bay for the whole engine, up inside what covers it
            skin.cover(f"lift_cover_{word}_{side}", hole, "lift", 100, word)
            if detail() < 2:
                out.join(V.lift_engine(.30, .92).at(sg*LIFT_X, y(s), -1.44))
            ship.engine(f"engine_lift_{word}_{side}", (sg*LIFT_X, y(s), -1.5), (0, 0, -1), .30, "lift", bay="lift")

    def wing(sg, side, flip):
        ui, uo = uvs[0](sg), uvs[1](sg)
        for u0, u1 in ((0, .55), (2.4, ELBOW)):
            out.join(flip(INNER.piece(u0, u1, 0, 1, uv=ui)))
        out.join(flip(V.fixed(INNER, .55, 2.4, [(.55, 2.4, .8)], ui)))
        S = OUTER.span
        for u0, u1 in ((0, .4), (3.4, S)):
            out.join(flip(OUTER.piece(u0, u1, 0, 1, uv=uo)))
        out.join(flip(V.fixed(OUTER, .4, 3.4, [(.4, 3.4, .78)], uo)))
        V.control(ship, f"flap_{side}", f"flap_{side}", INNER, sg, flip, .55, 2.4, .8, -26, ui)
        V.control(ship, f"flap_{side}_tip", f"flap_{side}", OUTER, sg, flip, .4, 3.4, .78, -26, uo)
        V.heat_panel(ship, f"panel_{side}_1", INNER, sg, flip, *IN_PANEL, ui, text="08")
        for k, p in enumerate(OUT_PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+2}", OUTER, sg, flip, *p, uo)
        out.join(flip(INNER.lines((.62, 2.48), ((.55, 2.4, .8),), skip=[IN_PANEL], big=1.3))).join(flip(OUTER.lines((.34, 1.825, 3.5), ((.4, 3.4, .78),), skip=OUT_PANELS, big=1.2)))
        out.join(flip(INNER.say("NO STEP", 1.5, .765, .07, V.LINEP, sg)))
        out.join(flip(pod().at(_e[0], y(5.5), _e[2])))
        tip = OUTER.at(S, .5)
        out.join(flip(V.tip_pod(.13, 2.6).at(*tip)))
        for word, up in (("up", 1), ("down", -1)):
            ship.engine(f"engine_tip_{word}_{side}", (sg*tip[0], tip[1], tip[2]+.13*up), (0, 0, up), .07, "small")
        if detail() < 2:
            out.join(flip(P.nav_light("lightgreen" if sg > 0 else "lightred", .045).turned("x", -90).at(tip[0], tip[1]+1.27, tip[2])))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.12), tip[1]+1.2, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .5, 5, "nav")
    V.both(ship, wing)

    S, both_ = FIN.span, (V.INKP, V.INKP)
    out.join(FIN.piece(0, .45, .70, 1, both_, fin_uv)).join(V.fixed(FIN, 0, S, [(.45, S, .70)], fin_uv, both_))
    V.control(ship, "rudder", "rudder_main", FIN, 1, lambda m: m, .45, S, .70, 25, fin_uv, mats=both_)
    out.join(FIN.lines((.42, 1.0), ((.45, S, .70),), (.38,), sides=(-1, 1), big=1.2))
    for sg in (1, -1):
        out.join(FIN.say("08", 1.33, .40, .46, V.PALE, sg, -sg, along="y")).join(FIN.say("HALLORAN VOLT", .70, .40, .13, V.LINEP, sg, -sg, along="y"))

    V.jets(skin, "nose_side", 24.3, .27, 2, .062)
    V.jets(skin, "nose_up", 24.3, .42, 2, .062)
    V.jets(skin, "nose_down", 25.12, .16, 2, .045)
    V.jets(skin, "tail_side", 3.3, .25, 3, .075)
    V.belly_camera(ship, (0, y(16.5), -1.562))
    ship.lamp("light_landing", (0, y(26.2), -1.32), "#FFF4E0", 7, 100, "landing", (0, .8, -.6))
    # names and numbers
    skin.number("08", PATCH)
    for port in (False, True):
        skin.say("HALLORAN VOLT", 20.55, -.42, port, .27, V.PALE)
        skin.say("RELAY", 7.2, -.45, port, .60, V.PALE)
        skin.say("KEEP CLEAR 20 M", 3.75, .55, port, .075, V.LINEP)
        skin.say("RESCUE", 18.75, .46, port, .08, V.LINEP)
        V.hatch(skin, 9.9, .05, port, .62, .42, "FUEL")
        V.hatch(skin, 18.75, .16, port, .40, .26, "PULL TO OPEN")
    skin.say("CARGO", 13.75, .15, True, .15, V.PALE)
    V.door_outline(skin, ENTRY)
    V.door_outline(skin, CARGO)
    V.button(ship, "door_entry", (HULL.half_width(14.55, -1.42)+.165, y(14.55), -1.42), (1, 0, 0), V.ORANGE, .16)
    V.button(ship, "door_cargo", (-HULL.half_width(13.55, -1.42)-.165, y(13.55), -1.42), (-1, 0, 0), V.ORANGE, .16)
    if fine():
        out.join(P.rod((0, y(29.1), -1.01), (0, y(30), -1.03), .014, STEEL, 12))
        out.join(P.lathe([(.040, 0), (.030, .06), (.014, .12)], V.TITAN, 20).moved(P.between((0, y(29.2), -1.012), (0, y(30), -1.03))))
        for sg in (1, -1):
            out.join(V.lamp_eye(HULL, 25.75, .5+sg*.38, .07))
        V.grab(ship, HULL, 14.55, Q(14.55, -.15), .5)
        V.grab(ship, HULL, 13.55, Q(13.55, -.35, True), .5)
        for s, m in ((9.9, "lightred"), (19.0, "light")):
            out.join(P.nav_light(m, .04).moved(V.on_hull(HULL, s, .5)))
    V.shapes(ship, HULL, (TAIL, 5.2, 9.2, 10.8, 19, 22.6, 29))
    ship.shape("nozzle", [(1.5*np.cos(a), y(b), .15+1.5*np.sin(a)) for a in np.arange(0, 6.28, .785) for b in (0, TAIL)])
    V.blade_shape(ship, INNER, "wing_inner")
    V.blade_shape(ship, OUTER, "wing_outer")
    ship.shape("fin", [FIN.at(u, c, s) for u in (0, S) for c in (.02, .98) for s in (1, -1)])
    for sg, side in ((1, "right"), (-1, "left")):
        ship.shape(f"pod_{side}", [(sg*_e[0]+.4*np.cos(a), y(b), _e[2]+.4*np.sin(a)) for a in np.arange(0, 6.28, 1.05) for b in (2.9, 8.1)])


def legs(ship, skin):
    """Nose leg folds forward ahead of the cockpit; main legs fold aft beside the combustion chamber."""
    nose_s, main_s = ORIGIN+9.3, ORIGIN-6.6
    qn = V.q_below(HULL, 23.4, .36)
    for sg, side in ((1, "right"), (-1, "left")):
        hole = skin.cut(21.98, 24.95, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 95, "high" if sg > 0 else "low", 0, .35)
        skin.well(hole, .7, top=-.55)
        q = sorted((V.q_below(HULL, 5, sg*1.28), V.q_below(HULL, 5, sg*1.98)))
        hole = skin.cut(4.12, 6.88, *q)
        skin.well(hole, 1, top=-.34)
        skin.cover(f"gear_door_{side}", hole, "gear", 85, "high" if sg > 0 else "low", 0, .35)
        leg = ship.part(f"gear_{side}", (sg*1.68, y(main_s), -.82))
        leg.join(P.gear_leg(-GROUND-.82, 1, .42, .30, .09, .36))
        ship.moves(leg, "gear", turn=88, axis="x", start=.3, end=1, rest=1)
        ship.foot(f"gear_{side}", (sg*1.68, y(main_s), GROUND))
    leg = ship.part("gear_nose", (0, y(nose_s), -.86))
    leg.join(P.gear_leg(-GROUND-.86, 2, .28, .15, .07, .32))
    ship.moves(leg, "gear", turn=-88, axis="x", start=.3, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))


# ---------------------------------------------------------------- rooms
def side_frame(s, z, sg, back=0.0):
    """On the side wall of a room at height z, looking inboard."""
    return R.panel_frame((sg*(rooms._hw(HULL, s, z, .14)-back), y(s), z), (-sg, 0, 0))


def inside(ship, skin):
    ins, out = ship.inside, ship.outside
    skin.cut(*ENTRY)
    skin.cut(*CARGO)
    for d in (ENTRY, CARGO):
        out.join(HULL.jamb(*d, .14, V.COMP))
    V.airstair(ship, skin, "door_entry", ENTRY, FLOOR, GROUND, ("cabin", "outside"), ext=.70)
    V.airstair(ship, skin, "door_cargo", CARGO, FLOOR, GROUND, ("hold", "outside"), ext=1.2, steps=False, seconds=5)
    bunk_port = skin.porthole(18.35, .08, .55, .32, True)
    R.room(ship, HULL, "engine_bay", "Engineer's bay", BAY, HOLD, FLOOR, CEIL, 0, floors=((BAY, 7.0, 1.10), (7.0, HOLD, 0)))
    R.room(ship, HULL, "hold", "Hold", HOLD, CABIN, FLOOR, CEIL, 0, holes=[CARGO])
    R.room(ship, HULL, "cabin", "Cabin", CABIN, COCKPIT, FLOOR, CEIL, 0, holes=[ENTRY, bunk_port])
    ins.join(HULL.jamb(*bunk_port, .15, V.COMP)).join(R.porthole_trim(HULL, 18.35, .08, .55, .32, True))
    R.partition(ship, HULL, BAY, FLOOR, CEIL, clad=(0, 1), gaps=((-1.7, 1.0, .87), (1.7, 1.0, .87)))      # the legs fold up through here, behind the casings
    for s, name, w, joins in ((HOLD, "door_bay", .9, ("engine_bay", "hold")), (CABIN, "door_hold", 1.0, ("hold", "cabin")),
                              (COCKPIT, "door_cockpit", .9, ("cabin", "cockpit"))):
        R.partition(ship, HULL, s, FLOOR, CEIL, [dict(name=name, x=0, w=w, h=2.25 if s == COCKPIT else 2.05,       # the step behind it lifts a person's head to 1.0
                                                      joins=joins, airtight=True)])
    engine_bay(ship)
    hold(ship)
    cabin(ship)
    cockpit(ship)
    if fine():
        for s in (8.42, 10.72, 13.28, 14.80, 16.04):
            ins.join(R.hoop(HULL, s, FLOOR, CEIL, sides=(1,) if s == 14.80 else (1, -1)))
        R.dress(ship, HULL, [(BAY+.05, 6.6), (6.6, 8.38), (8.46, 10.05)], FLOOR, CEIL, rail=.86, low=False)
        R.dress(ship, HULL, [(10.76, 12.0), (12.0, 13.24), (13.32, 14.05)], FLOOR, CEIL, sides=(1,))
        R.dress(ship, HULL, [(13.32, 14.05)], FLOOR, CEIL, sides=(-1,))
        R.dress(ship, HULL, [(10.15, 10.68)], FLOOR, CEIL)
        R.dress(ship, HULL, [(14.15, 14.76)], FLOOR, CEIL, sides=(1,))
        R.dress(ship, HULL, [(16.08, 17.38)], FLOOR, CEIL)
        R.dress(ship, HULL, [(17.42, 19.35)], FLOOR, CEIL, rail=.86, sides=(1,), low=False)
        for a, b in ((BAY, HOLD), (HOLD, CABIN), (CABIN, COCKPIT)):
            for x in (-.72, .72):
                ins.join(R.cables([(x, y(a)+.05, CEIL-.024), (x, y(b)-.05, CEIL-.024)], 4, .013, .034))
        for s, x in ((8.8, .5), (11.6, -.5), (15.4, .5), (17.6, .5)):
            ins.join(R.pull((x, y(s), CEIL), "y", (0, 0, -1), .3))


def drive(ship):
    """The long drive: a drum as long as a person, on the centre line, with its coils bare."""
    r, a, b, z = .66, BAY+.05, 7.15, -.12
    L, ins = b-a, ship.inside
    m = P.cyl(r*.80, L, "darkmetal", 56, bevel=.03)
    k = 9
    for i in range(k):                                                  # windings, brown at the ends and blue in the middle
        zc, q = .20+(L-.46)*i/(k-1), .078
        col = pal(V.mix(["#8A6A3E", "#7D5870", "#5C5C8C", "#7D5870", "#8A6A3E"], i/(k-1)), .32, .85)
        m.join(P.lathe([(r*.80, zc-q), (r*.93, zc-q), (r*.985, zc-q*.6), (r, zc), (r*.985, zc+q*.6), (r*.93, zc+q), (r*.80, zc+q)], col, 60))
        for t in range(6 if fine() else 0):
            c = chain(rot("z", 60*t+30), T(r*1.005, 0, zc))
            m.join(P.box(.030, .10, .10, V.TITAN, .006), c).join(K.bolt(.010, .008).turned("y", 90).at(.015, .03, 0), c).join(K.bolt(.010, .008).turned("y", 90).at(.015, -.03, 0), c)
    for t in range(6):                                                  # rods that hold the drum together, through the lugs
        c = chain(rot("z", 60*t+30), T(r*1.005, 0, 0))
        m.join(P.rod((0, 0, .02), (0, 0, L-.02), .013, STEEL, 14), c)
    m.join(P.lathe([(r*.80, L-.09), (r*1.05, L-.09), (r*1.06, L-.08), (r*1.06, L-.02), (r*1.03, L), (r*.80, L), (r*.74, L+.05), (r*.52, L+.05), (r*.50, L+.015)], [V.TITAN]*6+[V.BRONZE]*2, 60))
    m.join(P.lathe([(r*.50, L+.02), (r*.46, L+.045), (r*.42, L+.02)], V.TITAN, 40)).join(P.cyl(r*.42, .004, "lightamber", 36).at(z=L+.004)).join(P.cyl(r*.44, .006, "glass", 36).at(z=L+.022))
    if fine():
        m.join(V.bolts(K.round_about(r*.93, 24, L), .013, .012))
        for t in range(8):                                              # bars over the window
            m.join(P.rod((r*.46*np.cos(t*.7854), r*.46*np.sin(t*.7854), L+.04), (r*.10*np.cos(t*.7854), r*.10*np.sin(t*.7854), L+.05), .007, STEEL, 8))
        m.join(P.lathe([(r*.12, L+.035), (r*.12, L+.06), (r*.08, L+.068), (0, L+.068)], V.TITAN, 24))
    ins.join(m, chain(T(0, y(a), z), V.AFT))
    for s in (5.45, 6.62):                                              # cradles
        o = [(-.62, 0), (.62, 0), (.56, .10), (.50, z-r*.62-FLOOR), (-.50, z-r*.62-FLOOR), (-.56, .10)]
        ins.join(P.slab(o, -.045, .045, V.TITAN).moved(chain(T(0, y(s), FLOOR), rot("x", 90))))
        for x in (-.55, .55):
            ins.join(P.box(.16, .20, .02, V.TITAN, .005, (x, y(s), FLOOR+.01))).join(V.bolts([(x+e, y(s)+q, FLOOR+.02) for e in (-.05, .05) for q in (-.075, .075)], .012, .010))
    if fine():
        for x in (-.44, .44):
            ins.join(V.grip(.30, V.ORANGE, .016, .06).moved(chain(R.panel_frame((x, y(b)+.050, z), (0, 1, 0)), rot("z", 90))))
        ins.join(R.tag("LONG DRIVE", .62, .075, R.LABEL["long_drive"]), R.panel_frame((0, y(b)+.001, z+r*.88), (0, 1, 0)))
        for sg, mat in ((1, R.FROST), (-1, V.BRONZE)):                  # feed lines from the drum up into the ceiling
            for s in (5.7, 6.35):
                ins.join(V.pipe([(sg*.34, y(s), z+r*.55), (sg*.34, y(s), CEIL)], .035, mat))
        ins.join(R.status(.34, .20), R.panel_frame((.0, y(b)+.06, FLOOR+.26), (0, 1, 0))).join(P.box(.06, .12, .30, V.TITAN, .006, (0, y(b), FLOOR+.15)))
        for x in (-.26, .26):
            ins.join(R.loom([(x*.6, y(b)+.075, FLOOR+.20), (x*1.6, y(b)+.10, FLOOR+.12), (x*1.9, y(6.9), FLOOR+.07), (x*1.9, y(6.68), FLOOR+.07)], .010, V.ORANGE if x > 0 else BLACK))
    ship.solid((0, y((a+b)/2), (FLOOR+z+r)/2), (r*2.1, b-a+.1, z+r-FLOOR), kind="furniture")
    ship.term("term_long_drive", (0, y(b)+.08, z), "drive", (0, 1, 0))


def casing(ship, s0, s1, x0, back, h, rows):
    """Bolted casing over a lift engine and a leg, on both sides."""
    for sg in (1, -1):
        R.casing(ship, (sg*back, y((s0+s1)/2), FLOOR), (-sg, 0, 0), s1-s0, h, back-x0, rows, lambda p: p[1] > y(s0)+.03 and abs(p[0]) < back-.02 and p[2] > FLOOR+.072)
        ship.solid((sg*(x0+back)/2, y((s0+s1)/2), FLOOR+h/2), (back-x0, s1-s0, h), kind="furniture")


def engine_bay(ship):
    ins = ship.inside
    drive(ship)
    casing(ship, BAY+.05, 8.2, 1.02, 2.2, .88, [(1, 5, "slats")])
    for sg, use, s in ((1, "reactor", 7.70), (-1, "cooler", 7.70), (1, "engines", 6.74), (-1, "tanks", 6.74)):
        R.unit(ship, use, (sg*2.13, y(s), FLOOR+.88), (-sg, 0, 0), .94, .97, .56, along=-sg*.38 if s < 7 else 0)
    R.unit(ship, "shield", (2.16, y(9.05), FLOOR), (-1, 0, 0), 1.0, 1.05, .5)
    R.unit(ship, "air_plant", (-2.16, y(9.05), FLOOR), (1, 0, 0), 1.0, 1.05, .5)
    R.fuses(ship, (rooms._hw(HULL, 9.05, .32, .14)-.03, y(9.05), .28), (-1, 0, 0))
    ins.join(R.status(.52, .34), side_frame(9.05, .36, -1, .03))
    R.screen(ship, "screen_engineer", (-.95, y(9.945), .25), .55, .36, 0)
    ins.join(P.box(.62, .03, .44, V.TITAN, .01, (-.95, y(10.03), .25)))
    ship.term("term_power", (-.95, y(9.92), .25), "power", (0, -1, 0))
    R.lamp(ship, "light_bay", (0, y(8.9), CEIL), 1.6, 1.8, 6)
    R.lamp(ship, "light_drive", (0, y(6.2), CEIL), 1.8, 1.6, 6)
    R.extinguisher(ship, (1.0, y(10.05)-.014, FLOOR+.30), (0, -1, 0))


def hold(ship):
    ins = ship.inside
    for k in range(4):
        s = 10.72+.9*k
        for lvl in (0, 1):
            ship.crate_slot((1.48, y(s), FLOOR+.82*lvl), .8)
        ins.join(R.ring_mark(.86, .86).at(1.48, y(s), FLOOR))
    if fine():
        for sg in (1, -1):                                              # yellow line to the ramp
            ins.join(P.box(1.9, .05, .010, V.LINEP, .002, (-1.0, y(12+sg*.93), FLOOR+.004)))
        for s, sg in ((10.44, 1), (10.44, -1), (13.66, -1)):            # straps hanging ready
            f = side_frame(s, FLOOR+.95, sg, .055)
            for t in (-.08, .08):
                ins.join(P.box(.045, .52, .006, R.WEB, .001, (t, -.262, .012)), f).join(P.box(.06, .07, .022, STEEL, .005, (t, -.50, .016)), f).join(P.box(.05, .03, .034, STEEL, .004, (t, 0, .0)), f)
        R.hoist(ship, .35, y(10.35), y(13.9), CEIL)
    R.lamp(ship, "light_hold", (-.35, y(12.1), CEIL), 2.4, 2.0, 6)
    ship.term("term_cargo_door", (-1.98, y(13.45), .1), "doors", (1, 0, 0))
    ins.join(R.switch_box(), side_frame(13.50, .1, -1, .024))


def washroom(ship):
    """A cubicle on the port side with its own sliding door."""
    ins, x, s0, s1 = ship.inside, -.78, CABIN+.05, 15.6
    R.side_wall(ship, HULL, x, s0, s1, FLOOR, CEIL, [("door_washroom", 14.97, .86, 2.0, ("washroom", "cabin"))], clad=False)
    if fine():                                                          # pale inside, or the mirror across from it has only black to show
        door = next(p for p in ship.parts if p.name == "door_washroom")
        door.join(R.plate(.73, .92, R.SHELL, .006, .02, 0), chain(R.panel_frame((-.017, 0, 1.43), (-1, 0, 0))))
        for a, b in ((s0, 14.97-.43), (14.97+.43, s1)):
            if b-a > .2:
                ins.join(R.plate(b-a-.13, CEIL-FLOOR-.3, R.SHELL, .010, .02, 0), R.panel_frame((x-.046, y((a+b)/2+(.02 if a > s0 else -.02)), (CEIL+FLOOR)/2), (-1, 0, 0)))
    ins.join(R.cross_wall(HULL, s1, x+.045, -9, FLOOR, CEIL))
    H = CEIL-FLOOR
    ship.solid(((x-2.1)/2, y(s1), FLOOR+H/2), (2.1+x, .08, H))
    ship.room("washroom", "Washroom", (-1.95, y(s0), FLOOR), (x-.04, y(s1), CEIL), 0)
    ship.data["rooms"].insert(0, ship.data["rooms"].pop())      # first, because it stands inside another room
    ins.join(R.toilet().at(-1.60, y(s0)+.012, FLOOR))
    ship.solid((-1.60, y(s0)+.31, FLOOR+.22), (.42, .62, .44), kind="furniture")
    f = R.panel_frame((-1.93, y(15.23), FLOOR), (1, 0, 0))
    ins.join(R.cabinet(.56, .84, .36, [(1, 1, "door")], R.SHELL, "bare", bowl=0), f)
    ship.solid((-1.74, y(15.23), FLOOR+.42), (.38, .56, .84), kind="furniture")
    ins.join(P.upright(R.mirror(.40, .50), R.lean(lambda s, z: side_frame(s, z, -1, .002)[:3, 3], 15.23, .36, .42, .54), .43, .53, .30, V.TITAN)).join(R.shelf(.44, .10, R.SHELL, .03), side_frame(15.23, -.06, -1))
    if fine():
        ins.join(R.on_wall(R.bent_plate(1.36, 1.55, R.SHELL), HULL, 14.87, .0, True))            # pale wall panels
        g = R.panel_frame((-1.38, y(s0)+.001, FLOOR), (0, 1, 0))
        zs = np.linspace(.10, H-.05, 9)                                 # one pale board over the whole end, up along the curve of the hull
        ins.join(P.slab([(-.50, zs[-1]), (-.50, zs[0])]+[(rooms._hw(HULL, s0+.01, FLOOR+z, .14)-1.38-.03, z) for z in zs], 0, .030, R.SHELL), g).join(R.towel(.26).at(-.34, 1.12, .030), g)
        ins.join(P.slab([(.50, zs[0]), (.50, zs[-1])]+[(1.38+.03-rooms._hw(HULL, s1-.03, FLOOR+z, .14), z) for z in zs[::-1]], 0, .018, R.SHELL), R.panel_frame((-1.38, y(s1)-.031, FLOOR), (0, -1, 0)))
        ins.join(P.lathe([(.05, -.05), (.055, -.048), (.055, .048), (.05, .05), (.0075, .05), (.0075, -.05), (.05, -.05)], V.PALE, 28).moved(chain(g, T(.33, .78, .093), rot("y", 90)))).join(V.grip(.14, STEEL, .008, .062).at(.33, .78, .030), g)
        ins.join(P.lathe([(.030, 0), (.033, .01), (.033, .09), (.014, .105), (.014, .125), (0, .128)], pal("#3E6E6A", .3), 24).moved(chain(side_frame(15.23, -.06, -1), T(-.14, 0, .05), R.UPRIGHT)))
        ins.join(R.mug(V.PALE, .032, .08).moved(chain(side_frame(15.23, -.06, -1), T(.12, 0, .05), R.UPRIGHT)))
    ship.term("term_washroom", (-1.6, y(15.2), -.3), "wash", (1, 0, 0))
    R.lamp(ship, "light_washroom", (-1.3, y(14.85), CEIL), .5, .7, 3, width=.05)


def cabin(ship):
    ins = ship.inside
    washroom(ship)
    # galley: the counter is the cover of the front starboard lift engine, the port one is under the bunks
    f = R.panel_frame((1.86, y(18.42), FLOOR), (-1, 0, 0))
    case = R.cabinet(1.38, .82, .84, [(1, 3, "slats"), (.32, 3, "drawer")], top="bare", bowl=-.42).moved(f)
    ins.join(R.over_engine(case, FLOOR, 1))
    ship.solid((1.44, y(18.42), FLOOR+.40), (.86, 1.40, .80), kind="furniture")
    ins.join(R.cabinet(1.34, .44, .32, [(1, 3, "door")], foot=0), R.panel_frame((1.76, y(18.42), .42), (-1, 0, 0)))
    ins.join(R.hob().turned("x", -90).at(.10, .82, .58), f)
    ins.join(R.kettle().moved(R.UPRIGHT).turned("y", 150).at(.50, .82, .56), f)
    for k, m in enumerate((V.REDP, V.PALE, V.REDP)):
        ins.join(R.mug(m).moved(R.UPRIGHT).turned("y", -70+30*k).at(.26+.12*k, .82, .22), f)
    ship.term("term_galley", (1.15, y(18.4), FLOOR+.92), "kitchen", (-1, 0, 0))
    # bunks: one over the port lift engine, one above it
    case = R.cabinet(1.90, .80, .80, [(1, 3, "slats"), (.5, 3, "drawer")]).moved(R.panel_frame((-1.86, y(18.32), FLOOR), (1, 0, 0)))
    ins.join(R.over_engine(case, FLOOR, -1))
    for k, z in enumerate((-.34, .42)):
        ins.join(R.bunk(1.9, .72, pal(("#7A2A20", "#3C4650")[k], .95), 3+k).at(-1.41, y(18.32), z))
        ins.join(P.tube([(-1.045, y(17.92), z), (-1.045, y(17.92), z+.20), (-1.045, y(19.18), z+.20), (-1.045, y(19.18), z)], .013, V.TITAN, 12, .05))    # rail that keeps the sleeper in
        ins.join(P.tube([(-1.045, y(17.92), z+.11), (-1.045, y(19.18), z+.11)], .008, V.TITAN, 10))
    for s in (17.385, 19.255):
        ins.join(P.rod((-1.035, y(s), FLOOR), (-1.035, y(s), CEIL), .020, V.TITAN, 14)).join(F.flange(.020, V.TITAN).turned("x", 180).at(-1.035, y(s), CEIL)).join(F.flange(.020, V.TITAN).at(-1.035, y(s), FLOOR))
        ins.join(P.box(.70, .03, .05, V.TITAN, .005, (-1.40, y(s), .39)))
    ship.solid((-1.42, y(18.32), .05), (.74, 1.92, .85), kind="furniture")
    ins.join(F.ladder(1.80, .30, V.ORANGE, .28).turned("z", 90).at(-.995, y(17.64), FLOOR))
    for t in (-.15, .15):                                               # the ladder hooks on to the upper bunk
        ins.join(P.tube([(-.995, y(17.64)+t, .56), (-1.055, y(17.64)+t, .56), (-1.055, y(17.64)+t, .42)], .012, V.ORANGE, 10, .02))
    ship.term("term_bunk_low", (-1.1, y(18.3), -.2), "bunk", (1, 0, 0))
    ship.term("term_bunk_high", (-1.1, y(18.3), .55), "bunk", (1, 0, 0))
    R.unit(ship, "scanner", (-1.92, y(16.52), FLOOR), (1, 0, 0), .92, .95, .45)
    R.suit_locker(ship, (1.88, y(16.66), FLOOR), (-1, 0, 0), .7, 1.80, .46)
    ship.term("term_suit", (1.4, y(16.62), -.2), "suit", (-1, 0, 0))
    ship.term("term_door", (1.90, y(16.17), .1), "doors", (-1, 0, 0))
    R.lamp(ship, "light_cabin", (0, y(15.6), CEIL), 1.6, 1.6, 6)
    R.lamp(ship, "light_cabin_front", (0, y(18.0), CEIL), 1.4, 1.5, 5)
    ins.join(R.switch_box(), side_frame(16.18, .1, 1, .026))
    ins.join(R.first_aid(), side_frame(16.52, .22, -1, .028))
    R.extinguisher(ship, (.95, y(CABIN+.05)+.014, FLOOR+.30), (0, 1, 0))


def cockpit(ship):
    ins, a, b, f = ship.inside, COCKPIT, DASH, STEP
    step = 19.82                                                        # far enough in that your head clears the door frame
    ins.join(rooms.floor(HULL, a, step, FLOOR, .07, "grate", step=.2)).join(rooms.floor(HULL, step, b, f, .07, "grate", step=.3))
    ins.join(R.cross_wall(HULL, step+.02, 0, 9, FLOOR, f-.005, .04, .07)).join(R.cross_wall(HULL, step+.02, 0, -9, FLOOR, f-.005, .04, .07))
    for sg in (-1, 1):
        ins.join(R.plate(1.2, .30), R.panel_frame((sg*.95, y(step), (f+FLOOR)/2), (0, -1, 0)))
    ins.join(P.box(3.3, .05, .03, V.LINEP, .006, (0, y(step)+.015, f)))
    ship.room("cockpit", "Cockpit", (-1.1, y(a), FLOOR), (1.1, y(b), CEIL), 0)
    rooms.sheet(ship, (-1.9, y(a)), (1.9, y(step)), FLOOR-.06, .12)
    rooms.sheet(ship, (-1.8, y(step)), (1.8, y(b)), f-.2, .4)
    R.side_solids(ship, HULL, a, b, FLOOR, .15, .14, .7)
    s = HULL.lines(.3, (CANOPY[0],), a, b)
    for q0, q1 in ((.10, CANOPY[2]), (CANOPY[3], .90)):
        ins.join(HULL.skin(s, list(np.linspace(q0, q1, 22)), "composite", None, out=-.09).flipped())
    ins.join(HULL.skin([a, CANOPY[0]], list(np.linspace(CANOPY[2], CANOPY[3], 41)), "composite", None, out=-.09).flipped())
    if fine():
        for port in (False, True):
            for t in (20.05, 20.75, 21.40):                             # ribs from the floor to the rail
                qs = np.linspace(Q(t, f, port), CANOPY[3 if port else 2], 14)
                ins.join(P.tube([HULL.point(t, q, -.10) for q in qs]+[HULL.point(t, qs[-1], -.015)], .026, V.TITAN, 12))
            for t0, t1 in ((20.09, 20.71), (20.79, 21.36)):
                for z, h in ((-.58, .36), (-.14, .38)):
                    ins.join(R.on_wall(R.bent_plate(t1-t0-.06, h) if z < -.3 else R.quilt(t1-t0-.06, h), HULL, (t0+t1)/2, z, port, .09, -.002))
    rooms.partition(ship, HULL, b, FLOOR, .12, mats=("composite", "composite"))
    # close the space between the dash and the front of the glass, or the pilot sees into the nose
    ins.join(rooms.floor(HULL, 21.7, 23.4, .02, .05, "composite", step=.25))
    R.nose_wall(ship, HULL, CANOPY[1]-.015, -.02)
    ys, up, X = y(20.62), .66, .62                                      # 70 cm between the seats to climb in
    DZ, d = .47, y(21.42)                                               # the dash rises with the seats
    m = R.dash(ship, d+.06, y(b)-.05, 2.0, DZ, .44, 14, over=.04)          # a short cowl, which hides none of the screens
    for sg, name, role in ((-1, "seat_pilot", "pilot"), (1, "seat_crew", "engineer")):
        x = sg*X
        ins.join(R.console(.50, .74, up).at(x, ys-.04, f))
        ins.join(R.tub_seat().at(x, ys, f+up))
        ship.solid((x, ys-.1, f+.45), (.54, .9, .9), kind="furniture")
        ship.seat(name, (x, ys, f+up+.36), (x, ys+.02, f+up+1.12), role)
        R.pedals(ship, x, y(21.66), f+.62, .13, .24)
        R.screen(ship, ("screen_main", "screen_crew")[sg > 0], (x, d+.06, DZ-.235), .56, .30, 14)  # far enough out that the panel covers none of it
        ins.join(R.lights(5, .035).at(x, -.018, .002), m)
    R.cockpit_controls(ship, -X, ys, f+up-.12, .37, 1)
    for sg in (-1, 1) if fine() else ():                                # the crew seat gets switches, not a second stick
        c = X+sg*.37
        ins.join(R.console(.17, .74, .36).at(c, ys+.06, f+up+.04))
        for t in (-.28, .28):
            ins.join(P.rod((c, ys+.06+t, f), (c, ys+.06+t, f+up+.05), .018, V.TITAN, 12))
        top = f+up+.407
        if sg > 0:
            ins.join(R.switches(8).at(c-.036, ys+.16, top)).join(R.switches(8, guard_every=9).at(c+.040, ys+.16, top)).join(R.gauge(.03, 10).at(c, ys-.10, top)).join(R.gauge(.03, -50).at(c, ys-.20, top))
        else:
            ins.join(F.pad(.13, .30, .035, R.STUFF, .015).at(c, ys-.12, top+.012)).join(R.lights(4).at(c, ys+.10, top)).join(R.status(.15, .15), chain(T(c, ys+.27, top-.004)))
    for v, t in ((-.13, 40), (-.29, -60)):
        ins.join(R.gauge(.058, t).at(0, v, .002), m)
    for k, use in enumerate(("gear", "lights", "mode", "panels")):
        x, v = (-.20, -.20, .20, .20)[k], (-.13, -.27)[k % 2]                   # between the screens, where they can be seen
        ins.join(R.key(use.upper(), ("lightgreen", "lightgreen", "lightamber", V.ORANGE)[k]).at(x, v, .002), m)
        ship.term(f"term_{use}", (x, d+.13, DZ-.05+v), use, (0, -1, 0), 1.8)
    for k in range(5):
        ins.join(R.toggle(V.PALE if k % 2 else V.ORANGE).at(X-.16+.08*k, -.385, .002), m)
    for sg in (1, -1):
        ins.join(R.pull(HULL.point(20.4, CANOPY[2] if sg > 0 else CANOPY[3], -.02), "y", (-sg, 0, 0), .3))
    R.lamp(ship, "light_cockpit", (0, y(19.60), HULL.point(19.60, .5, -.09)[2]), .5, 1.3, 5, True)
    for sg, n in ((-1, "pilot"), (1, "crew")):                          # a line under the lip of the dash for each seat
        R.glow(ship, f"light_dash_{n}", (sg*X-.26, d+.08, DZ-.045), (sg*X+.26, d+.08, DZ-.045), (0, -.42, .24), 1.6, 2.6)
    R.rail_glow(ship, HULL, CANOPY, 20.1, 21.3, -.11, .16, 1.6, 3)
