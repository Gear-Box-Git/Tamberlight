"""Halloran Volt Relay: a 30 m courier. A long thin nose, a fat waist round the long drive, cranked
wings with a tank pod at each elbow, and one tall fin."""
import functools
import numpy as np
from shipkit import Atlas, Hull, Mesh, Ship, T, chain, detail, fine, guns, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal
from arc_44 import volt as V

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
FIN = V.Blade([(0, y(8.6), y(3.2), .20), (.7, y(6.7), y(2.9), .17), (2.05, y(4.0), y(1.9), .07)], (0, 1.45), 90)
IN_PANEL, OUT_PANELS = (.75, 2.35, .30, .72), [(.4, 1.75, .28, .70), (1.9, 3.3, .26, .68)]
LIFT_X, LIFT_S = 1.44, (ORIGIN-5.4, ORIGIN+5.4)
WALLS = dict(wall_mat="composite", floor_mat="grate", ceil_mat="composite")
M2 = ("composite", "composite")


@functools.cache
def paint():
    at = Atlas(4096, 4096, V.INK, rough=.5, seed=8)
    at.px_per_m = 130
    hull = V.region_for(at, HULL, 130, LENGTH)
    V.livery(hull, HULL, [TAIL, 3.7, 5.2, 7.2, 9.2, 10.6, 13.3, 15, 15.95, 17.6, 19.5, 21.2, 23.4, 24.6, LENGTH], 25.4, "08", "HALLORAN VOLT", "RELAY",
             (16.15, 17.6, -.55, .75), 1.5, tail=4.2, px=130, name_at=20.6, name_z=-.44)
    for port in (False, True):
        hull.line([(s, Q(s, (.06 if s < 21.4 else .06-(s-21.4)*.15), port)) for s in np.linspace(19.5, 23.5, 28)], 4, V.LINE)
        for s in (4.95, 9.25):                                          # yellow bands either side of the drive
            hull.rect(s, min(Q(s, -1.2, port), Q(s, 1.5, port)), s+.12, max(Q(s, -1.2, port), Q(s, 1.5, port)), V.LINE)
        for t, s in (("LONG DRIVE", 6.15), ("KEEP CLEAR 20 M", 8.2)):
            hull.text(t, s, Q(s, .52, port), 17, V.LINE, turn=port)
        hull.text("RESCUE", 19.0, Q(19.0, .55, port), 13, V.LINE, turn=port)
    hull.text("CARGO", 13.5, Q(13.5, .1, True), 20, V.WHITE, turn=True)
    hull.text("STEP", 14.6, Q(14.6, -.85), 13, V.LINE)
    uvs = []
    for blade, ribs, panels, lo, hi in ((INNER, (.4, 2.5), [IN_PANEL], 2.0, 10.9), (OUTER, (1.82, 3.45), OUT_PANELS, 1.6, 7.9)):
        star, left, under, uv = V.wing_uv(at, blade, 110, y(lo), y(hi))
        for reg, sg in ((star, 1), (left, -1), (under, 1)):
            m = lambda u, b, sg=sg: (sg*u, b)
            V.paint_blade(reg, blade, m, ribs, .03, 110, .80)
            if reg is under:
                reg.tiles(0, y(lo), blade.span, y(hi), 16, "#262422")
                continue
            for p in panels:
                V.paint_heat(reg, blade, m, *p, 16)
            if blade is INNER:
                u, b = blade.local(1.55, .52)
                reg.text("08", sg*u, b, 92, V.WHITE)
        uvs.append(uv)
    lo, hi, S = y(1.7), y(8.8), FIN.span
    w, h = int((hi-lo)*110), int(S*110)
    fs, fp = at.region(w, h, a=(lo, hi), b=(0, S)), at.region(w, h, a=(-hi, -lo), b=(0, S))
    for reg, sg in ((fs, 1), (fp, -1)):
        m = lambda u, b, sg=sg: (sg*b, u)
        V.paint_blade(reg, FIN, m, (.7, 1.72), .05, 110, .70)
        reg.poly([m(*FIN.local(u, c)) for u, c in ((1.74, .05), (S, .05), (S, 1), (1.74, 1))], V.RED)
        u, b = FIN.local(1.18, .40)
        reg.text("08", sg*b, u, 62, V.WHITE)
        u, b = FIN.local(.52, .425)
        reg.text("HALLORAN VOLT", sg*b, u, 14, V.LINE)
    return at, hull, uvs, (lambda side, u, b: fs.uv(b, u) if side < 0 else fp.uv(-b, u))


def build():
    ship = Ship("relay", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, uvs, fin_uv = paint()
    skin = V.Skin(ship, HULL, reg, .45, 64)
    inside(ship, skin)
    outside(ship, skin, uvs, fin_uv)
    skin.close()
    guns.turret(ship, "turret_1", (0, 1.5), "Lash", 4, "Halloran")
    return ship


def pod(r=.40, length=5.6):
    """Tank slung at the elbow of the wing, lying along Y with its middle on the origin."""
    a, b = -length/2, length/2
    p = [(.05, a), (r*.62, a+.35), (r, a+1.5), (r, b-1.7), (r*.8, b-.85), (r*.76, b-.75), (r*.42, b-.25), (.02, b)]
    m = P.lathe(p, [V.COMP]*4+[V.LINEP]+[V.PALE]*2, 28).moved(V.AFT)
    if detail() < 2:
        for k in (a+1.5, -.1, b-1.7):
            m.join(P.lathe([(r, -.03), (r+.018, -.025), (r+.018, .025), (r, .03)], V.TITAN, 28).moved(chain(T(0, k, 0), V.AFT)))
    return m


def outside(ship, skin, uvs, fin_uv):
    out = ship.outside
    out.join(V.nozzle(1.5, 4.0, .3).moved(chain(T(0, y(0), .15), V.AFT)))
    ship.engine("engine_main", (0, y(0), .15), (0, -1, 0), 1.5)
    n = 57 if fine() else 21
    ring = [HULL.point(TAIL, q)[::2] for q in np.linspace(0, 1, n)[:-1]]
    out.join(P.slab(ring, 0, .02, "foil").moved(chain(T(0, y(TAIL)+.15, 0), rot("x", 90))))
    out.join(P.tube([HULL.point(TAIL, q) for q in np.linspace(0, 1, n)], .05, V.TITAN, 8))

    skin.glass(skin.cut(*CANOPY), (20.7,), .026)
    skin.vent(skin.cut(*SPINE), .09, 0, "darkmetal")
    if detail() < 2:
        top = lambda s, x: HULL.point(s, .5)[2]-.05-abs(x)*.05
        for x, m, r in ((-.20, V.ORANGE, .024), (-.10, STEEL, .032), (0, V.ORANGE, .024), (.10, pal("#8A6A3E", .35, .85), .032), (.20, V.ORANGE, .024)):
            out.join(P.tube([(x, y(s), top(s, x)) for s in np.linspace(10.65, 18.55, 9)], r, m, 8))
        for s in np.arange(11.2, 18.5, 1.0):
            out.join(P.box(.60, .08, .05, "bare", .01, (0, y(s), top(s, 0)+.03)))
    # the drive waist: slots of foil round the drum, between the hoops
    for a, b in ((5.35, 6.05), (6.2, 6.9), (7.5, 8.2), (8.35, 9.05)):
        for q0, q1 in ((.355, .435), (.565, .645)):
            skin.vent(skin.cut(a, b, q0, q1), .06, 5)
    if detail() < 2:
        k = 41 if fine() else 17
        for s in (5.15, 7.2, 9.2):
            out.join(P.tube([HULL.point(s, q, .012) for q in np.linspace(.2, .8, k)], .032, V.TITAN, 8))

    legs(ship, skin)
    for i, s in enumerate(LIFT_S):
        for sg, side in ((1, "right"), (-1, "left")):
            word = ("aft", "fore")[i]
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.36)), V.q_below(HULL, s, sg*(LIFT_X+.36))))
            hole = skin.cut(s-.40, s+.40, *q)
            out.join(HULL.jamb(*hole, .08, DARK))
            skin.cover(f"lift_cover_{word}_{side}", hole, "lift", 100, word)
            if detail() < 2:
                out.join(V.lift_engine(.30, .92).at(sg*LIFT_X, y(s), -1.44))
            ship.engine(f"engine_lift_{word}_{side}", (sg*LIFT_X, y(s), -1.5), (0, 0, -1), .30, "lift", bay="lift")

    def wing(sg, side, flip):
        ui, uo = uvs[0](sg), uvs[1](sg)
        for u0, u1, c0, c1 in ((0, .55, 0, 1), (.55, 2.4, 0, .8), (2.4, ELBOW, 0, 1)):
            out.join(flip(INNER.piece(u0, u1, c0, c1, uv=ui)))
        S = OUTER.span
        for u0, u1, c0, c1 in ((0, .4, 0, 1), (.4, 3.4, 0, .78), (3.4, S, 0, 1)):
            out.join(flip(OUTER.piece(u0, u1, c0, c1, uv=uo)))
        V.control(ship, f"flap_{side}", f"flap_{side}", INNER, sg, flip, .55, 2.4, .8, -26, ui)
        V.control(ship, f"flap_{side}_tip", f"flap_{side}", OUTER, sg, flip, .4, 3.4, .78, -26, uo)
        V.heat_panel(ship, f"panel_{side}_1", INNER, sg, flip, *IN_PANEL, ui)
        for k, p in enumerate(OUT_PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+2}", OUTER, sg, flip, *p, uo)
        out.join(flip(pod().at(_e[0], y(5.5), _e[2])))
        tip = OUTER.at(S, .5)
        out.join(flip(V.tip_pod(.13, 2.6).at(*tip)))
        for word, up in (("up", 1), ("down", -1)):
            ship.engine(f"engine_tip_{word}_{side}", (sg*tip[0], tip[1], tip[2]+.13*up), (0, 0, up), .07, "small")
        if detail() < 2:
            out.join(flip(P.nav_light("lightgreen" if sg > 0 else "lightred", .045).turned("x", -90).at(tip[0], tip[1]+1.2, tip[2])))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.12), tip[1]+1.2, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .5, 5, "nav")
    V.both(ship, wing)

    S = FIN.span
    out.join(FIN.piece(0, .45, .70, 1, uv=fin_uv)).join(FIN.piece(0, S, 0, .70, uv=fin_uv))
    V.control(ship, "rudder", "rudder_main", FIN, 1, lambda m: m, .45, S, .70, 25, fin_uv)

    V.jets(ship, HULL, "nose_side", 24.3, .27, 2, .07)
    V.jets(ship, HULL, "nose_up", 24.3, .42, 2, .07)
    V.jets(ship, HULL, "nose_down", 25.0, .12, 2, .06)
    V.jets(ship, HULL, "tail_side", 3.3, .25, 3, .08)
    V.belly_camera(ship, (0, y(16.5), -1.58))
    ship.lamp("light_landing", (0, y(26.2), -1.32), "#FFF4E0", 7, 100, "landing", (0, .8, -.6))
    if fine():
        out.join(P.rod((0, y(29.1), -1.01), (0, y(30), -1.03), .014, STEEL, 8))
        for sg in (1, -1):
            out.join(P.cyl(.07, .02, "light", 14).moved(V.on_hull(HULL, 26.2, .5+sg*.38)))
        out.join(P.handle(.5, V.ORANGE, .014, .05).moved(V.on_hull(HULL, 14.62, Q(14.62, -.2))))
        out.join(P.handle(.5, V.ORANGE, .014, .05).moved(V.on_hull(HULL, 13.4, Q(13.4, -.25, True))))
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
        hole = skin.cut(22.05, 24.95, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 95, "high" if sg > 0 else "low", 0, .35)
        skin.well(hole, .7, top=-.55)
        q = sorted((V.q_below(HULL, 5, sg*1.28), V.q_below(HULL, 5, sg*1.98)))
        hole = skin.cut(4.12, 6.88, *q)
        skin.well(hole, 1, top=-.34)
        skin.cover(f"gear_door_{side}", hole, "gear", 85, "high" if sg > 0 else "low", 0, .35)
        leg = ship.part(f"gear_{side}", (sg*1.68, y(main_s), -.82))
        leg.join(P.gear_leg(-GROUND-.82, 1, .42, .30, .09))
        ship.moves(leg, "gear", turn=-88, axis="x", start=.3, end=1, rest=1)
        ship.foot(f"gear_{side}", (sg*1.68, y(main_s), GROUND))
    leg = ship.part("gear_nose", (0, y(nose_s), -.86))
    leg.join(P.gear_leg(-GROUND-.86, 2, .28, .15, .07, .32))
    ship.moves(leg, "gear", turn=88, axis="x", start=.3, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))


# ---------------------------------------------------------------- rooms
def inside(ship, skin):
    ins, out = ship.inside, ship.outside
    skin.cut(*ENTRY)
    skin.cut(*CARGO)
    for d in (ENTRY, CARGO):
        out.join(HULL.jamb(*d, .14, V.COMP))
    V.airstair(ship, skin, "door_entry", ENTRY, FLOOR, GROUND, ("cabin", "outside"), ext=1.0)
    V.airstair(ship, skin, "door_cargo", CARGO, FLOOR, GROUND, ("hold", "outside"), ext=1.2, seconds=5)
    bunk_port = skin.porthole(18.35, .08, .55, .32, True)
    rooms.room(ship, HULL, "engine_bay", "Engineer's bay", BAY, HOLD, FLOOR, CEIL, 0, **WALLS)
    rooms.room(ship, HULL, "hold", "Hold", HOLD, CABIN, FLOOR, CEIL, 0, holes=[CARGO], **WALLS)
    rooms.room(ship, HULL, "cabin", "Cabin", CABIN, COCKPIT, FLOOR, CEIL, 0, holes=[ENTRY, bunk_port], **WALLS)
    ins.join(HULL.jamb(*bunk_port, .15, V.COMP))
    for a, b in ((BAY, HOLD), (HOLD, CABIN), (CABIN, COCKPIT)):
        V.coves(ship, HULL, a, b, FLOOR, CEIL)
    rooms.partition(ship, HULL, BAY, FLOOR, CEIL, mats=M2)
    for s, name, w, joins in ((HOLD, "door_bay", .9, ("engine_bay", "hold")), (CABIN, "door_hold", 1.0, ("hold", "cabin")),
                              (COCKPIT, "door_cockpit", .9, ("cabin", "cockpit"))):
        rooms.partition(ship, HULL, s, FLOOR, CEIL, [dict(name=name, x=0, w=w, h=2.05, joins=joins, airtight=True, frame=V.TITAN)], mats=M2)
    # A standing person needs more headroom under the cockpit door's lintel than it has, to take the step behind it.
    for q in ship.data["solids"]:
        if q["door"] is None and abs(q["pos"][2]+y(COCKPIT)) < .1 and abs(q["pos"][0]) < .01 and q["pos"][1] > .8:
            q["pos"][1], q["half"][1] = CEIL-.03, .03
    engine_bay(ship)
    hold(ship)
    cabin(ship)
    cockpit(ship)
    if fine():
        for s in (8.45, 10.55, 13.55, 14.75, 16.2):
            ins.join(V.hoop(HULL, s, FLOOR, CEIL-.02))
        for a, b in ((BAY, HOLD), (HOLD, 11.0), (13.0, CABIN), (15.95, COCKPIT)):
            for z in (-.05, .85):
                ins.join(V.fasteners(HULL, a, b, z, every=.3))
        for x in (-.75, .75):
            ins.join(V.cables([(x, y(BAY)+.1, CEIL-.05), (x, y(COCKPIT)-.1, CEIL-.05)], 4, .014, .036, (1, 0, 0)))
        for s, x in ((8.8, .5), (12, .5), (15.4, .5), (17.6, .5)):
            ins.join(V.pull((x, y(s), CEIL-.01), "y", (0, 0, -1), .3))


def housing(ship, s0, s1, x0, x1, top):
    """Foil-sided box over a lift engine or leg, both sides, with a pull handle. Returns nothing."""
    ins, h, mid = ship.inside, top-FLOOR, (s0+s1)/2
    for sg in (1, -1):
        x = sg*(x0+x1)/2
        ins.join(P.box(x1-x0, s1-s0, .05, V.TITAN, .01, (x, y(mid), top-.02)))
        ins.join(P.box(.03, s1-s0, h, "foil", 0, (sg*(x0+.03), y(mid), FLOOR+h/2)))
        for s in (s0+.02, s1-.02):
            ins.join(P.box(x1-x0, .03, h, "foil", 0, (x, y(s), FLOOR+h/2)))
            ins.join(P.box(.05, .05, h, V.TITAN, .008, (sg*(x0+.02), y(s), FLOOR+h/2)))
        ship.solid((x, y(mid), FLOOR+h/2), (x1-x0, s1-s0, h), kind="furniture")
        ins.join(P.handle(.4, V.ORANGE, .016, .05).moved(V.panel_frame((sg*(x0+.012), y(s1-.45), top-.2), (-sg, 0, 0))))


def drive(ship):
    """The long drive: a drum as long as a person, on the centre line, with its coils bare."""
    r, a, b, z = .66, BAY+.05, 7.15, -.12
    m = P.cyl(r*.80, b-a, "bare", 40, bevel=.03)
    for k in range(9):
        c = "#5C5C8C" if k % 2 else "#7D5870"
        h = .12
        zc = .16+k*(b-a-.42)/8.5
        m.join(P.lathe([(r*.80, zc), (r*.97, zc+.015), (r*.97, zc+h-.015), (r*.80, zc+h)], COPPER if k % 3 == 0 else pal(c, .32, .85), 40))
    m.join(P.lathe([(r*1.04, b-a-.12), (r*1.04, b-a+.02), (r*.55, b-a+.06), (r*.5, b-a+.02), (.02, b-a+.02)], V.TITAN, 40))
    if fine():
        for k in range(12):
            t = 2*np.pi*k/12
            m.join(P.cyl(.028, .035, STEEL, 6).at(r*.80*np.cos(t), r*.80*np.sin(t), b-a+.03))
        for k in range(6):                                              # rods that hold the drum together
            t = 2*np.pi*(k+.5)/6
            m.join(P.rod((r*1.03*np.cos(t), r*1.03*np.sin(t), 0), (r*1.03*np.cos(t), r*1.03*np.sin(t), b-a), .022, V.TITAN))
    ship.inside.join(m, chain(T(0, y(a), z), V.AFT))
    ins = ship.inside
    ins.join(P.cyl(.30, .02, "glass", 28).moved(chain(T(0, y(b)+.035, z), V.AFT)))
    ins.join(P.cyl(.10, .025, "lightamber", 16).moved(chain(T(0, y(b)+.035, z), V.AFT)))
    for s in (5.4, 6.7):                                                # cradle
        ins.join(P.box(1.1, .10, z-r*.8-FLOOR+.12, V.TITAN, .012, (0, y(s), (FLOOR+z-r*.8+.12)/2)))
    for x in (-.42, .42):
        ins.join(P.handle(.32, V.ORANGE, .018, .07).moved(chain(V.panel_frame((x, y(b)+.03, z), (0, 1, 0)), rot("z", 90))))
    ins.join(P.box(.6, .012, .08, pal(V.LABEL["long_drive"], .5), 0, (0, y(b)+.02, z+r+.09))).join(P.box(.04, .03, .2, V.TITAN, 0, (0, y(b), z+r+.02)))
    ship.solid((0, y((a+b)/2), (FLOOR+z+r)/2), (r*2.1, b-a+.1, z+r-FLOOR), kind="furniture")
    ship.term("term_long_drive", (0, y(b)+.08, z), "drive", (0, 1, 0))


def engine_bay(ship):
    ins = ship.inside
    drive(ship)
    housing(ship, BAY+.05, 8.2, 1.02, 2.2, -.32)
    for sg, use, s in ((1, "reactor", 7.68), (-1, "cooler", 7.68), (1, "engines", 6.7), (-1, "tanks", 6.7)):
        V.unit(ship, use, (sg*2.0, y(s), -.30), (-sg, 0, 0), .92, .95, .55)
    V.unit(ship, "shield", (2.12, y(9.05), FLOOR+.04), (-1, 0, 0), 1.0, 1.0, .5)
    V.unit(ship, "air_plant", (-2.12, y(9.05), FLOOR+.04), (1, 0, 0), 1.0, 1.0, .5)
    V.fuses(ship, (2.08, y(9.05), .32), (-1, 0, 0))
    ins.join(P.box(.05, .7, .5, "composite", .01, (-2.08, y(9.05), .35)))
    V.screen(ship, "screen_engineer", (-.95, y(9.98), .25), .55, .36, 0)
    ship.term("term_power", (-.95, y(9.95), .25), "power", (0, -1, 0))
    V.lamp(ship, "light_bay", (0, y(8.9), CEIL), 1.6, 1.8, 6)
    V.lamp(ship, "light_drive", (0, y(6.2), CEIL), 1.8, 1.6, 6)
    ins.join(P.extinguisher().turned("z", 180).at(1.0, y(9.98), FLOOR+.5))


def hold(ship):
    ins = ship.inside
    for k in range(4):
        s = 10.72+.9*k
        for lvl in (0, 1):
            ship.crate_slot((1.48, y(s), FLOOR+.82*lvl), .8)
        ins.join(P.box(.86, .86, .012, V.LINEP, 0, (1.48, y(s), FLOOR+.004))).join(P.box(.80, .80, .014, "grate", 0, (1.48, y(s), FLOOR+.005)))
    if fine():
        for z in (-.45, .35):                                           # strap rails on both walls
            for sg, a, b in ((1, 10.3, 13.95), (-1, 10.3, 10.85), (-1, 13.15, 13.95)):
                pts = [(sg*(HULL.half_width(s, z)-.21), y(s), z) for s in np.linspace(a, b, 4)]
                ins.join(P.tube(pts, .02, V.ORANGE, 8))
                for p in pts:
                    ins.join(P.rod(p, (p[0]+sg*.08, p[1], p[2]), .014, STEEL))
        for sg in (1, -1):                                              # yellow line to the ramp
            ins.join(P.box(1.9, .05, .012, V.LINEP, 0, (-1.0, y(12+sg*.95), FLOOR+.004)))
        ins.join(P.box(.10, 3.6, .06, V.TITAN, .01, (.35, y(12.1), CEIL-.05)))       # hoist rail
        ins.join(P.box(.2, .3, .14, V.LINEP, .02, (.35, y(11.4), CEIL-.14))).join(P.rod((.35, y(11.4), CEIL-.2), (.35, y(11.4), CEIL-.42), .008, STEEL))
        ins.join(P.box(.05, .03, .1, V.ORANGE, .01, (.35, y(11.4), CEIL-.46)))
    V.lamp(ship, "light_hold", (-.35, y(12.1), CEIL), 2.4, 2.0, 6)
    ship.term("term_cargo_door", (-1.98, y(13.45), .1), "doors", (1, 0, 0))
    ins.join(P.box(.06, .16, .22, DARK, .01, (-1.98, y(13.45), .1))).join(P.box(.02, .05, .05, "lightgreen", .004, (-1.945, y(13.45), .15)))


def washroom(ship):
    """A cubicle on the port side with its own sliding door."""
    ins, x, s0, s1, dy = ship.inside, -.78, CABIN+.05, 15.6, .44
    c, H = y((s0+s1)/2), CEIL-FLOOR
    for a, b in ((y(s0), c-dy), (c+dy, y(s1))):
        ins.join(P.box(.06, b-a, H, "composite", .006, (x, (a+b)/2, FLOOR+H/2)))
        ship.solid((x, (a+b)/2, FLOOR+H/2), (.08, b-a, H))
    ins.join(P.box(.06, dy*2, H-2.0, "composite", 0, (x, c, CEIL-(H-2.0)/2)))
    ship.solid((x, c, CEIL-(H-2.0)/2), (.08, dy*2, H-2.0))
    ins.join(P.door_frame(dy*2-.02, 2.0, .10, V.TITAN, .05).turned("z", 90).at(x, c, FLOOR))
    leaf = ship.part("door_washroom", (x+.055, c, FLOOR), where="inside")
    leaf.join(P.door_leaf(dy*2, 1.98, thick=.03, port=False).turned("z", 90))
    ship.moves(leaf, "door_washroom", slide=dy*2-.02, axis="y")
    ship.door("door_washroom", (x, c, FLOOR), (dy*2-.02, 2.0), ("washroom", "cabin"))
    ship.solid((x, c, FLOOR+1), (.04, dy*2, 2.0), door="door_washroom")
    # front wall, cut to the hull
    zs = np.linspace(FLOOR, CEIL, 9)
    v = [p for z in zs for p in ((x, y(s1), z), (-HULL.half_width(s1, z, .10), y(s1), z))]
    f = [(i*2, i*2+1, i*2+3, i*2+2) for i in range(8)]
    ins.join(Mesh().add(v, f+[k[::-1] for k in f], "lining"))
    ship.solid(((x-2.1)/2, y(s1), FLOOR+H/2), (2.1+x, .08, H))
    ship.room("washroom", "Washroom", (-1.95, y(s0), FLOOR), (x-.04, y(s1), CEIL), 0)
    ship.data["rooms"].insert(0, ship.data["rooms"].pop())      # first, because it stands inside another room
    ins.join(P.cyl(.20, .40, V.PALE, 20, r2=.24, bevel=.02).at(-1.62, y(14.55), FLOOR)).join(P.cyl(.235, .04, DARK, 20, bevel=.01).at(-1.62, y(14.55), FLOOR+.40))
    ship.solid((-1.65, y(14.55), FLOOR+.22), (.55, .5, .44), kind="furniture")
    ins.join(P.box(.34, .5, .12, V.PALE, .03, (-1.75, y(15.25), -.35))).join(P.tube([(-1.88, y(15.25), -.3), (-1.88, y(15.25), -.1), (-1.72, y(15.25), -.1)], .014, STEEL))
    ins.join(P.box(.02, .42, .5, "bare", .006, (-1.93, y(15.25), .32)))
    ship.term("term_washroom", (-1.6, y(15.2), -.3), "wash", (1, 0, 0))
    ins.join(P.strip_light(.5, .06).at(-1.3, y(14.85), CEIL))
    ship.lamp("light_washroom", (-1.3, y(14.85), CEIL-.12), "#EEF3FF", .7, 3)


def cabin(ship):
    ins = ship.inside
    washroom(ship)
    housing(ship, 17.75, 19.1, 1.02, 1.85, -.42)
    # galley: the counter is the cover of the front starboard lift engine
    top = -.40
    ins.join(P.box(.86, 1.36, .03, "bare", .006, (1.44, y(18.42), top)))
    ins.join(P.box(.30, 1.30, .42, "composite", .012, (1.60, y(18.42), .62)))
    ship.term("term_galley", (1.15, y(18.4), top+.1), "kitchen", (-1, 0, 0))
    # bunks: one over the port lift engine, one above it
    for k, z in enumerate((-.34, .42)):
        ins.join(V.bunk(1.9, .70, pal(("#7A2A20", "#3C4650")[k], .95)).at(-1.40, y(18.32), z))
        if fine():
            ins.join(P.box(.012, 1.6, .10, pal("#3E3D3B", .95), .02, (-1.045, y(18.32), z+.16)))
        for s in (17.42, 19.22):
            ins.join(P.rod((-1.06, y(s), FLOOR), (-1.06, y(s), CEIL), .022, V.TITAN))
    ship.solid((-1.42, y(18.32), .05), (.74, 1.92, .85), kind="furniture")
    ins.join(P.ladder(1.55, .30, V.ORANGE, .28).turned("z", 90).at(-1.02, y(17.58), FLOOR))
    ship.term("term_bunk_low", (-1.1, y(18.3), -.2), "bunk", (1, 0, 0))
    ship.term("term_bunk_high", (-1.1, y(18.3), .55), "bunk", (1, 0, 0))
    V.unit(ship, "scanner", (-1.92, y(16.35), FLOOR+.04), (1, 0, 0), 1.0, .9, .45)
    V.suit_locker(ship, (1.88, y(16.62), FLOOR+.02), (-1, 0, 0), .7, 1.75, .46)
    ship.term("term_suit", (1.4, y(16.62), -.2), "suit", (-1, 0, 0))
    ship.term("term_door", (1.90, y(16.12), .1), "doors", (-1, 0, 0))
    V.lamp(ship, "light_cabin", (0, y(15.6), CEIL), 1.6, 1.6, 6)
    V.lamp(ship, "light_cabin_front", (0, y(18.0), CEIL), 1.4, 1.5, 5)
    if fine():
        ins.join(P.lathe([(.075, 0), (.08, .02), (.07, .16), (.03, .19), (.02, .21)], STEEL, 18, True, True).at(1.55, y(17.95), top+.015))
        for s in (18.2, 18.33):
            ins.join(P.lathe([(.035, 0), (.04, .09), (.036, .09), (.032, .01)], V.REDP, 14, True).at(1.5, y(s), top+.015))
        ins.join(P.box(.36, .40, .02, DARK, .004, (1.42, y(18.78), top+.02)))
        for s in (18.0, 18.42, 18.84):
            ins.join(P.box(.015, .36, .34, V.COMP, .006, (1.445, y(s), .62))).join(P.box(.02, .12, .03, V.ORANGE, .006, (1.432, y(s), .50)))
        ins.join(P.box(.06, .16, .22, DARK, .01, (1.93, y(16.12), .1))).join(P.box(.02, .05, .05, "lightgreen", .004, (1.895, y(16.12), .15)))
        ins.join(P.box(.10, .34, .26, V.PALE, .02, (-1.88, y(16.35), .12))).join(P.box(.012, .12, .035, V.REDP, 0, (-1.825, y(16.35), .12))).join(P.box(.012, .035, .12, V.REDP, 0, (-1.825, y(16.35), .12)))
        ins.join(P.extinguisher().at(.85, y(CABIN)+.16, FLOOR+.5))


def cockpit(ship):
    ins, a, b, f = ship.inside, COCKPIT, DASH, STEP
    step = 19.82                                                        # far enough in that your head clears the door frame
    ins.join(rooms.floor(HULL, a, step, FLOOR, .11, "grate")).join(rooms.floor(HULL, step, b, f, .10, "grate"))
    ins.join(P.box(3.5, .04, f-FLOOR, "composite", 0, (0, y(step), (f+FLOOR)/2-.01))).join(P.box(3.4, .06, .03, V.LINEP, 0, (0, y(step), f)))
    ship.room("cockpit", "Cockpit", (-1.1, y(a), FLOOR), (1.1, y(b), CEIL), 0)
    rooms.sheet(ship, (-1.9, y(a)), (1.9, y(step)), FLOOR-.06, .12)
    rooms.sheet(ship, (-1.8, y(step)), (1.8, y(b)), f-.2, .4)
    V.side_solids(ship, HULL, a, b, FLOOR, .15, .14, .7)
    s = HULL.lines(.4, (CANOPY[0],), a, b)
    for q0, q1 in ((Q(20.6, -1.2), CANOPY[2]), (CANOPY[3], Q(20.6, -1.2, True))):
        ins.join(HULL.skin(s, list(np.linspace(q0, q1, 8)), "composite", None, out=-.09).flipped())
    ins.join(HULL.skin([a, CANOPY[0]], list(np.linspace(CANOPY[2], CANOPY[3], 17)), "composite", None, out=-.09).flipped())
    rooms.partition(ship, HULL, b, FLOOR, .12, mats=M2)
    # close the space between the dash and the front of the glass, or the pilot sees into the nose
    ins.join(rooms.floor(HULL, 21.7, 23.4, .02, .05, "composite", step=.25))
    V.nose_wall(ship, HULL, CANOPY[1]-.015, -.02)
    ys, up, X = y(20.62), .66, .62                                      # 70 cm between the seats to climb in
    for sg, name, role in ((-1, "seat_pilot", "pilot"), (1, "seat_crew", "engineer")):
        x = sg*X
        ins.join(P.box(.52, .74, up, "composite", .015, (x, ys-.04, f+up/2)))
        ins.join(V.tub_seat().at(x, ys, f+up))
        ship.solid((x, ys-.1, f+.45), (.54, .9, .9), kind="furniture")
        ship.seat(name, (x, ys, f+up+.36), (x, ys+.02, f+up+1.12), role)
        for t in (-1, 1):
            ins.join(P.box(.12, .03, .2, V.TITAN, .008).turned("x", 25).at(x+t*.13, y(21.72), f+.36))
    V.cockpit_controls(ship, -X, ys, f+up-.12, .37, 1)
    if fine():                                                          # the crew seat gets switches, not a second stick
        for sg in (-1, 1):
            ins.join(P.box(.14, .72, .34, "composite", .012, (X+sg*.36, ys+.06, f+up+.21))).join(P.box(.15, .73, .02, V.TITAN, .004, (X+sg*.36, ys+.06, f+up+.39)))
        for k in range(8):
            for t in (-.03, .03):
                p = (X+.36+t, ys-.2+.07*k, f+up+.40)
                ins.join(P.cyl(.011, .02, STEEL, 8).at(*p)).join(P.cyl(.005, .035, V.PALE if k % 3 else V.ORANGE, 6).at(p[0], p[1], p[2]+.02))
    DZ = .26                                                            # the dash rises with the seats
    # dash: a low cowl, a screen for each seat, gauges between
    d = y(21.62)
    ins.join(P.box(2.0, .46, .05, pal("#262524", .95), .02).turned("x", -10).at(0, d+.12, .20+DZ))
    ins.join(P.box(2.0, .04, .85+DZ, "composite", .008, (0, d+.20, -.24+DZ/2)))
    V.screen(ship, "screen_main", (-X, d-.04, -.02+DZ), .56, .30, 16)
    V.screen(ship, "screen_crew", (X, d-.04, -.02+DZ), .56, .30, 16)
    for z in (.06+DZ, -.10+DZ):
        m = chain(T(0, d-.02, z), rot("x", 76))
        ins.join(P.lathe([(0, .02), (.058, .02), (.058, .035), (.072, .035), (.072, 0)][::-1], V.TITAN, 20).moved(m)).join(P.cyl(.057, .024, V.PALE, 20).moved(m))
        ins.join(P.box(.004, .04, .002, V.REDP).moved(chain(m, T(0, .015, .026), rot("z", 30))))
    ins.join(P.box(.16, .16, .30, "composite", .01, (0, d+.10, DZ)))
    for k, use in enumerate(("gear", "lights", "mode", "panels")):
        x = -X-.21+.14*k
        ins.join(P.box(.03, .02, .03, ("lightgreen", "lightgreen", "lightamber", V.ORANGE)[k], .004, (x, d-.05, -.24+DZ)))
        ship.term(f"term_{use}", (x, d-.05, -.24+DZ), use, (0, -1, 0), 1.8)
    ins.join(P.box(.86, .03, .08, "composite", .006, (-X, d-.03, -.24+DZ)))
    for sg in (1, -1):
        p = HULL.point(20.7, CANOPY[2] if sg > 0 else CANOPY[3], -.12)
        ins.join(V.pull(p, "y", (-sg, 0, 0), .3))
    ins.join(P.strip_light(.5, .05).turned("z", 90).at(0, y(19.62), 1.32))
    ship.lamp("light_cockpit", (0, y(20.0), 1.15), "#EEF3FF", 1.3, 5)
