"""Rooms: engine room, hold, workshop, mess, lobby, nose, and the wheelhouse up the stair."""
import numpy as np
from shipkit import Mesh, T, chain, fine, fittings, parts, prims as P, rooms, rot
from shipkit.print import printed
from shipkit.soft import shelf
from shipkit.things import coat, peg
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from .hull import BAY, CAB, CABTOP, CEIL, DOOR, FLOOR, HULL, LOW, PORTS, Q, y
from .outside import BASE, TOP, ZB, ZT, normal

S = dict(engine=(3.6, 8.9), hold=(8.9, 17.4), shop=(17.4, 21.0), mess=(21.0, 24.4), lobby=(24.4, 27.7), nose=(27.7, 31.0))
STAIR = (24.9, 27.7, -1.06, .82)                            # foot s, top s, x, width
NOSE = pal("#6A7268", .65)


def hull_at(s, z, inset=.17, port=False):
    return HULL.point(s, Q(s, z, port), -inset)


def rib(ship, s, z1, mat=YELLOW, r=.05):
    qs = np.linspace(Q(s, FLOOR), Q(s, z1-.03), 25)
    side = [HULL.point(s, q, -.17) for q in qs]
    ship.inside.join(P.tube(side+[(-p[0], p[1], p[2]) for p in side[::-1]], r, mat, 14, 0))
    for sg in (-1, 1):                                       # foot plates
        ship.inside.join(P.box(.16, .20, .014, mat, .003, (sg*(side[0][0]-.02), y(s), FLOOR+.007)))


def bulkhead(ship, s, z1, a, b, style, x, w, h, slide, mats):
    leaf, stripe, frame = W.STYLE[style]
    name = f"door_{a}_{b}"
    rooms.partition(ship, HULL, s, FLOOR, z1, [dict(name=name, x=x, w=w, h=h, joins=(a, b), airtight=True, slide=slide, stripe=stripe, frame=frame)], mats=mats)
    part = next(p for p in ship.parts if p.name == name)
    part.f = [(i, leaf if m == "lining" else m, sm, u) for i, m, sm, u in part.f]
    hw = w/2+.16                                             # welded collar, a foot plate under each end
    for d in (-.13, .13):
        ship.inside.join(P.tube([(x-hw, y(s)+d, FLOOR), (x-hw, y(s)+d, FLOOR+h+.16), (x+hw, y(s)+d, FLOOR+h+.16), (x+hw, y(s)+d, FLOOR)], .04, YELLOW, 14, .08))
        for sg in (-1, 1):
            ship.inside.join(P.box(.13, .11, .012, YELLOW, .002, (x+sg*hw, y(s)+d, FLOOR+.006)))
    hw_ = HULL.half_width(s, .6)-.17                         # stiffeners on what is left of the wall
    for sg in (-1, 1):
        a_, b_ = sorted((x+sg*(hw+.05), sg*hw_))
        for f in ((.5,) if b_-a_ < 1.3 else (.33, .67)):
            u = a_+(b_-a_)*f
            top = min(z1, 1.55)
            for d in (-1, 1):
                ship.inside.join(P.box(.05, .035, top-FLOOR, STEEL, .004, (u, y(s)+d*.066, (top+FLOOR)/2)))
                for z in np.arange(FLOOR+.2, top, .4):
                    ship.inside.join(W._face(W.rivet(.010, .006, DARK)).turned("z", 0 if d < 0 else 180).at(u, y(s)+d*.0835, z))


def inside(ship, sh):
    if not fine():
        return
    ins, F = ship.inside, FLOOR
    side = lambda a, b: [h for h in PORTS+[DOOR] if a < h[0] and h[1] < b]
    room = lambda n, label, z1, wall, floor, ceil, **k: W.room(ship, HULL, n, label, *S[n], F, z1, 0, wall_mat=wall, floor_mat=floor, ceil_mat=ceil, holes=side(*S[n]), **k)
    room("engine", "Engine room", 1.6, "plate", "grate", "ribbed")
    room("hold", "Salvage hold", CEIL, "ribbed", "deck", "plate", ceil_hole=(10.0, 16.4, -1.25, 1.25))
    room("shop", "Workshop", CEIL, pal(W.GREEN, .7), "deck", "lining")
    room("mess", "Mess and bunks", CEIL, "lining", "deck", "canvas")
    f0, f1, sx, sw = STAIR
    hole = (25.0, f1, sx-sw/2-.05, sx+sw/2+.05)
    room("lobby", "Suit lobby", LOW, "lining", "grate", "lining", ceil_hole=hole)
    room("nose", "Scanner room", LOW, NOSE, "deck", "ribbed")
    rooms.partition(ship, HULL, S["engine"][0], F, 1.6, mats=("lining", "plate"))
    bulkhead(ship, 8.9, CEIL, "engine", "hold", "harrow", -.6, 1.1, 2.05, 1, ("plate", "ribbed"))
    bulkhead(ship, 17.4, CEIL, "hold", "shop", "ostrell", .3, 1.5, 2.3, -1, ("ribbed", pal(W.GREEN, .7)))
    bulkhead(ship, 21.0, CEIL, "shop", "mess", "calloway", -.1, .85, 2.0, 1, (pal(W.GREEN, .7), pal(W.TEAL, .7)))
    bulkhead(ship, 24.4, CEIL, "mess", "lobby", "reef", .35, 1.0, 2.1, 1, (pal("#A5563A", .7), "lining"))
    bulkhead(ship, 27.7, LOW, "lobby", "nose", "volt", .5, .9, 1.98, -1, ("lining", NOSE))
    rooms.partition(ship, HULL, S["nose"][1], F, LOW, mats=(NOSE, "lining"))
    for h in PORTS:                                          # portholes from inside
        s, z, port = (h[0]+h[1])/2, HULL.point((h[0]+h[1])/2, (h[2]+h[3])/2)[2], h[2] > .5
        p, n = normal(s, (h[2]+h[3])/2)
        c = p-n*.14
        ins.join(P.lathe([(.375, -.05), (.375, .036), (.365, .044), (.262, .048), (.240, .034), (.235, 0), (.235, -.135)], STEEL, 40), P.between(c, c-n))
        ins.join(W.bolts(parts.round_about(.318, 10), .011, .009), P.between(c-n*.045, c-n))
        ship.solid((p[0]-np.sign(p[0])*.02, p[1], p[2]), (.12, .5, .5))
    for h in PORTS:
        sg = -1 if h[2] > .5 else 1
        for lo, hi in ((F, -.3), (.6, LOW)):
            zc = min(HULL.half_width(h[0], z) for z in (lo+.05, hi))
            ship.solid((sg*(zc+.05), y((h[0]+h[1])/2), (lo+hi)/2), (.2, h[1]-h[0]+.02, hi-lo))
    ins.join(W.inner(HULL, DOOR, .22, YELLOW))
    for s, z, m in ((5.95, 1.6, YELLOW), (7.75, 1.6, YELLOW), (9.7, CEIL, YELLOW), (16.7, CEIL, YELLOW), (18.0, CEIL, STEEL), (22.55, CEIL, COPPER), (29.3, LOW, pal(W.ORANGE))):
        rib(ship, s, z, m)
    for s in (11.2, 12.6, 14.0, 15.4):                       # hold ribs stop at the roof doors
        for port in (0, 1):
            q = [hull_at(s, z, .17, port) for z in np.linspace(F, CEIL-.04, 20)]
            ins.join(P.tube(q, .055, YELLOW, 14)).join(P.box(.16, .20, .014, YELLOW, .003, (q[0][0], y(s), F+.007)))
            ins.join(P.slab([(0, 0), (.30, 0), (0, -.30)], -.012, .012, YELLOW).moved(np.array([[1-2*(not port), 0, 0, q[-1][0]], [0, 0, 1.0, y(s)], [0, 1, 0, CEIL-.01], [0, 0, 0, 1]])))
    # coaming round the roof doors
    zt = 2.33
    a, b = y(10.0), y(16.4)
    for sg in (-1, 1):
        q = [(sg*1.25, a, CEIL), (sg*1.25, b, CEIL), (sg*1.45, b, 2.12), (sg*1.45, a, 2.12)]
        ins.add(q if sg < 0 else q[::-1], [(0, 1, 2, 3)], YELLOW)
        ins.join(P.rod((sg*1.25, a, CEIL), (sg*1.25, b, CEIL), .022, YELLOW, 12))
        ship.solid((sg*1.5, (a+b)/2, 2.1), (.3, b-a, .5))
    for yy, fw in ((a, 1), (b, -1)):
        q = [(1.25, yy, CEIL), (-1.25, yy, CEIL), (-1.45, yy, 2.1), (-.7, yy, zt), (.7, yy, zt), (1.45, yy, 2.1)]
        ins.add(q if fw > 0 else q[::-1], [tuple(range(6))], YELLOW)
        ins.join(P.rod((-1.25, yy, CEIL), (1.25, yy, CEIL), .022, YELLOW, 12))
    ship.solid((0, y(13.2), 2.4), (2.8, 6.4, .1), door="bay_top")
    for n, top, m in (("engine", 1.6, "plate"), ("hold", CEIL, "ribbed"), ("shop", CEIL, pal(W.GREEN, .7)), ("mess", CEIL, "lining"), ("lobby", LOW, "lining"), ("nose", LOW, DARK)):
        for z in (F, top):
            W.seal(ship, HULL, *S[n], z, m, [DOOR] if n == "lobby" and z < 0 else ())
    kit = walls(ship, side)
    engine_room(ship, sh, kit)
    hold(ship, sh, kit)
    shop(ship, sh, kit)
    mess(ship, sh, kit)
    lobby(ship, sh, kit)
    nose(ship, sh, kit)
    wheelhouse(ship, sh, hole)


def walls(ship, side):
    """Cover strips, odd plates and conduit on every wall. Returns the kits by (room, port)."""
    kit = {}
    tops = dict(engine=1.6, hold=CEIL, shop=CEIL, mess=CEIL, lobby=LOW, nose=LOW)
    ribs = dict(engine=(5.95, 7.75), hold=(9.7, 11.2, 12.6, 14.0, 15.4, 16.7), shop=(18.0,), mess=(22.55,), lobby=(), nose=(29.3,))
    for n, (a, b) in S.items():
        for port in (False, True):
            k = kit[n, port] = W.WallKit(ship, HULL, a+.05, b-.05, FLOOR, tops[n], port, .14, side(a, b), [(s-.07, s+.07, -3, 3) for s in ribs[n]], 3+port)
            k.keep += [((h[0]+h[1])/2-.40, (h[0]+h[1])/2+.40, z-.40, z+.40) for h in side(a, b) if h != DOOR and (h[2] > .5) == port for z in [HULL.point(h[0], (h[2]+h[3])/2)[2]]]
    for (n, port), z, m in ((("engine", 0), .72, STEEL), (("engine", 1), .72, STEEL), (("shop", 0), .86, STEEL), (("shop", 1), .86, STEEL), (("mess", 0), -.62, pal(W.TEAL, .6)), (("mess", 1), -.62, pal(W.TEAL, .6)),
                            (("lobby", 1), -.30, STEEL), (("nose", 0), -.50, STEEL), (("nose", 1), -.50, STEEL)):
        k = kit[n, bool(port)]
        s0, s1 = k.s
        k.strips([s for s in np.arange(s0+.55, s1-.2, 1.15)], [z], m)
    k = kit["lobby", False]
    k.trim(DOOR, YELLOW, .035, .016, False)
    k.strips([], [-.55], STEEL)
    for n, port, *p, c in (("engine", 0, 4.0, 4.9, -.9, -.2, W.TEAL), ("engine", 1, 3.75, 4.6, -.6, .3, W.ORANGE), ("shop", 1, 18.15, 19.0, .95, 1.5, W.CREAM), ("shop", 0, 19.4, 20.5, .92, 1.4, W.OCHRE),
                           ("mess", 0, 21.12, 21.55, -.5, .4, W.ORANGE), ("mess", 1, 21.2, 22.3, .62, 1.25, W.GREEN), ("lobby", 1, 24.6, 25.5, -.95, -.35, W.ORANGE), ("lobby", 1, 26.3, 27.4, -.2, .55, W.GREEN),
                           ("lobby", 0, 26.45, 27.5, .52, .88, W.CREAM), ("nose", 0, 27.85, 28.25, -1.0, -.55, W.OCHRE), ("nose", 1, 29.45, 30.6, -.98, -.56, W.CREAM)):
        kit[n, bool(port)].plate(*p, pal(c, .6))
    for n, z, m in (("engine", 1.02, 3), ("shop", 1.55, 2), ("mess", 1.45, 2), ("lobby", .72, 2), ("nose", .60, 3)):
        for port in (False, True):
            if n == "lobby" and not port:
                continue
            kit[n, port].conduit(z, .013, m)
    for port in (False, True):                               # hold: conduit behind the ribs, a kick strip
        kit["hold", port].conduit(1.45, .016, 3)
        kit["hold", port].strips([], [-1.05], YELLOW)
    return kit


def engine_room(ship, sh, kit):
    F, ins, up = FLOOR, ship.inside, 1.6-FLOOR
    W.put(ship, W.reactor(.62, 2.1), .75, y(4.75), F, 180, (1.5, 1.5, 2.4))
    ship.term("term_reactor", (.75, y(5.6), F+1.1), "reactor", (0, 1, 0), 1.3)
    W.against(ship, W.machine(1.6, .7, 2.0, pal(W.OCHRE), 3, "pump", up), 2.26, y(6.85), F, -90, (1.6, .7, 2.1))
    ship.term("term_engines", (1.45, y(6.85), F+1.1), "engines", (-1, 0, 0))
    W.against(ship, W.machine(1.3, .55, 1.7, pal(W.SLATE), 5, "cooler", up), -2.24, y(7.15), F, 90, (1.3, .55, 1.8))
    ship.term("term_cooler", (-1.6, y(7.15), F+1.0), "cooler", (1, 0, 0))
    W.against(ship, W.machine(1.3, .55, 1.9, pal(W.CREAM), 6, "coil", up), -2.12, y(5.15), F, 90, (1.3, .55, 2.0))
    ship.term("term_shield", (-1.5, y(5.15), F+1.0), "shield", (1, 0, 0))
    W.against(ship, W.machine(1.3, .5, 1.6, pal(W.ORANGE), 8, "drive", up), -.75, y(3.66), F, 180, (1.3, .5, 1.7))
    ship.term("term_drive", (-.75, y(4.25), F+1.0), "long_drive", (0, 1, 0), 1.3)
    ins.join(W.pipes([(-1.05, y(3.65), 1.42), (-1.05, y(8.85), 1.42)], 4, .05, .13, 0, (1, 0, 0), wall=(0, 0, .18)))
    ins.join(W.pipes([(1.55, y(8.85), 1.38), (1.55, y(4.6), 1.38), (1.55, y(4.6), 1.6)], 3, .045, .12, 2, (1, 0, 0), wall=(0, 0, .22)))
    for x, s in ((1.55, 5.4), (1.67, 8.3)):
        ins.join(W.valve(.09, RED, .07).turned("x", 180).at(x, y(s), 1.36))
    W.against(ship, W.toolbox(.5, .24, .24, W.RUST), 1.75, y(8.45), F, -90)
    kit["engine", False].box(8.25, -.30, W.extinguisher())
    for s in (5.2, 7.6):
        W.light(ship, f"engine_{int(s)}", -.4 if s < 6 else .3, y(s), 1.605, True, 1.0, 6)


def skip(seed=7):
    """Open steel bin of parts somebody will sort one day, standing on z = 0, 1.1 by .7."""
    rng = np.random.default_rng(seed)
    m = P.box(1.1, .7, .03, DARK, .004, (0, 0, .115))
    for sx, sy, w, a in ((0, -1, 1.1, 0), (0, 1, 1.1, 0), (-1, 0, .7, 90), (1, 0, .7, 90)):
        m.join(P.box(w, .02, .44, pal(W.OCHRE), .004).turned("z", a).at(sx*.54, sy*.34, .34)).join(P.box(w+.04, .05, .04, YELLOW, .006).turned("z", a).at(sx*.54, sy*.34, .57))
    for x in (-.4, 0, .4):
        for e in (-1, 1):
            m.join(P.box(.04, .02, .42, YELLOW, .003, (x, e*.358, .34)))
    for x in (-.42, .42):
        m.join(P.box(.12, .66, .10, DARK, .006, (x, 0, .05)))
    for x, yy, z, a, g in ((-.28, .02, .325, 18, W.motor(.10, .30)), (.05, .14, .325, -30, W.motor(.08, .26)), (.32, -.05, .325, 74, W.coil(.15, pal(W.ORANGE))), (-.10, -.16, .345, 10, W.valve(.10, RED, .10)), (.28, .18, .325, 40, W.tin(.07, .16, W.GREEN))):
        m.join(g.turned("z", a).at(x, yy, z))
    for k, (x, c) in enumerate(((-.42, COPPER), (-.36, STEEL), (.44, pal(W.GREEN)), (.10, STEEL))):       # pipe ends leaning on the rim
        q = [(x, .26, .15), (x+.05*k, -.26, .62), (x+.06*k, -.40, .74)]
        m.join(P.tube(q, .022+.006*(k % 2), c, 12, .06)).join(P.lathe([(.020+.006*(k % 2), .0), (.036, .0), (.036, .014), (.018, .014)], STEEL, 14).moved(P.between(q[2], np.subtract(q[2], np.subtract(q[2], q[1])))))
    for z in (.20, .24, .30):                                # offcuts lying under it all
        m.join(P.box(rng.uniform(.5, .8), rng.uniform(.3, .5), .02, pal((W.CREAM, W.GREEN, W.GREYP)[int(z*50) % 3], .6, .2), .003).turned("z", rng.uniform(-12, 12)).turned("x", 4).at(rng.uniform(-.08, .08), 0, z))
    return m


def bellstand():
    """An engine bell waiting for an engine: mouth down on a timber pallet, chained."""
    m = W.boards(1.2, 1.2, .03, "x", 3, .14).at(0, 0, .115)
    for x in (-.52, 0, .52):
        m.join(P.box(.10, 1.18, .1155, pal("#6B4F33", .9), .008, (x, 0, .05775)))
    m.join(W.nozzle(.50, .95, .4, COPPER, 48, False).at(0, 0, .163))
    for a in (0, 90, 180, 270):                              # chocks under the lip
        m.join(P.box(.16, .10, .055, pal("#6B4F33", .9), .004, (.47, 0, .150)).turned("z", a+45))
    m.join(P.lathe([(.195, 1.075), (.275, 1.078), (.275, 1.112), (.215, 1.116)], STEEL, 40)).join(P.cyl(.215, .022, pal("#9A7448", .9), 40, bevel=.004).at(0, 0, 1.108))
    m.join(W.bolts([(.247*np.cos(t), .247*np.sin(t), 1.112) for t in np.linspace(0, 2*np.pi, 13)[:-1]], .011, .010))
    for a in (45, 135, 225, 315):
        c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
        m.join(P.tube([(.56*c, .56*s, .13), (.545*c, .545*s, .19), (.34*c, .34*s, .86), (0, 0, 1.40)][:3], .012, pal(W.OCHRE, .9), 8, .05)).join(P.box(.06, .06, .03, STEEL, .004, (.56*c, .56*s, .145)))
    m.join(P.lathe([(.335, .84), (.355, .845), (.355, .875), (.335, .88)], pal(W.OCHRE, .9), 40))
    return m


def hold(ship, sh, kit):
    F, ins = FLOOR, ship.inside
    for i, (x, s, c) in enumerate(((-1.35, 10.6, W.ORANGE), (-1.35, 12.0, W.GREEN), (1.35, 10.6, W.BLUE), (1.35, 12.0, W.CREAM),
                                   (-1.35, 13.4, None), (1.35, 13.4, None), (-1.35, 14.8, None), (1.35, 14.8, None))):
        ship.crate_slot((x, y(s), F))
        ins.join(P.ring(P.rounded(1.3, 1.3, .08), P.rounded(1.2, 1.2, .06), 0, .004, YELLOW).at(x, y(s), F))
        for a in (-1, 1):                                    # lashing points let into the deck
            for b in (-1, 1):
                ins.join(P.lathe([(0, .004), (.045, .004), (.050, 0)][::-1], STEEL, 18).at(x+a*.62, y(s)+b*.62, F)).join(P.tube([(x+a*.62-.028, y(s)+b*.62, F), (x+a*.62-.022, y(s)+b*.62, F+.030), (x+a*.62+.022, y(s)+b*.62, F+.030), (x+a*.62+.028, y(s)+b*.62, F)], .006, STEEL, 8, .012))
        if c and i in (0, 3):
            W.put(ship, P.crate(c), x, y(s), F, 0, (1.2, 1.2, 1.2))
    W.put(ship, bellstand(), -1.62, y(16.25), F, 0, (1.2, 1.2, 1.3))
    W.put(ship, skip(), 1.15, y(9.42), F, 0, (1.1, .75, .7))
    ins.join(sh.plate("hold").at(.3, y(17.35)-.055, 1.20))
    for z in (1.10, 1.30):                                   # battens that carry the sign over the ribs
        ins.join(P.box(1.76, .062, .03, "wood", .003, (.3, y(17.35)-.022, z)))
    for port in (False, True):                               # strap rails, turned into the wall at both ends
        k = kit["hold", port]
        r = [k.at(float(s), -.40, .10) for s in np.linspace(10.2, 16.0, 12)]
        a, b = k.at(10.2, -.40, 0), k.at(16.0, -.40, 0)
        ins.join(P.tube([a, *r, b], .025, YELLOW, 14, .05))
        for p, q in ((a, r[0]), (b, r[-1])):
            ins.join(W.collar(.026, YELLOW).moved(P.between(p, q)))
        for s in (10.55, 11.9, 13.1, 14.7, 15.75):           # webbing hung over it, a buckle on each
            f = k.frame(s, -.40, .10)
            g = P.tube([(0, .028, -.42), (0, .030, 0), (0, 0, .030), (0, -.030, 0), (0, -.030, -.55)], .006, pal(W.ORANGE, .9), 6, .02)
            g.v = [(x*5, a_, b_) for x, a_, b_ in g.v]
            ins.join(g.join(P.box(.075, .016, .05, STEEL, .004, (0, -.036, -.42))), f)
    W.put(ship, W.drum(W.ORANGE), 2.02, y(16.95), F, 0, (.6, .6, .9))
    W.put(ship, W.drum(W.GREYP), 2.05, y(9.30), F, 0, (.6, .6, .9))
    kit["hold", False].box(16.25, .1, W.switchbox(.18, .30))
    ship.term("term_bay", tuple(hull_at(16.25, .1, .34)), "bay_top", (-1, 0, 0))
    ship.term("term_tanks", (-1.75, y(9.42), F+.9), "tanks", (1, 0, 0))
    W.against(ship, W.machine(.85, .40, 1.5, pal(W.GREEN), 9, "tanks"), -2.24, y(9.42), F, 90, (.85, .40, 1.6))
    kit["hold", False].box(17.05, -.35, W.extinguisher())
    for k, (x, s) in enumerate(((-1.75, 11), (1.75, 11), (-1.75, 15.2), (1.75, 15.2))):
        W.light(ship, f"hold_{k}", x, y(s), CEIL-.02, k % 2 == 0, .9, 7)


def shop(ship, sh, kit):
    F, ins = FLOOR, ship.inside
    W.against(ship, W.bench(2.4, 11, wall=False), 2.32, y(19.25), F, -90, (2.4, .7, 1.0))
    ins.join(W.toolwall(1.35, .75, 11).at(1.45, y(21.0)-.052, F+1.35))
    W.against(ship, W.shelf(1.5, 1.5, .45, 5, 4), -2.30, y(18.95), F, 90, (1.5, .5, 1.5))
    W.against(ship, W.shelf(1.2, 1.5, .45, 6, 4), -2.30, y(20.32), F, 90, (1.2, .5, 1.5))
    W.put(ship, W.stool(W.BLUE), 1.25, y(19.7), F, 0, (.36, .36, .5))
    g = Mesh()                                               # gas bottles chained to the wall
    for x, c in ((-.22, W.RUST), (.22, W.BLUE)):
        g.join(P.lathe([(.17, 0), (.18, .02), (.18, 1.10), (.165, 1.20), (.11, 1.29), (.05, 1.33), (.05, 1.36)], pal(c, .4), 32, True).at(x)).join(P.lathe([(.05, 1.36), (.06, 1.365), (.06, 1.50), (.05, 1.53), (0, 1.53)], STEEL, 20).at(x))
    for z in (.45, .95):
        g.join(P.tube([(-.46, .20, z), (-.44, -.02, z), (-.30, -.187, z), (.30, -.187, z), (.44, -.02, z), (.46, .20, z)], .009, STEEL, 8, .10)).join(P.box(1.0, .02, .06, DARK, .003, (0, .212, z)))
    for x in (-.22, .22):
        g.join(W._face(W.gauge(.035)).at(x, -.060, 1.45))
    W.put(ship, g, 1.45, y(20.73), F, 0, (.9, .45, 1.3))
    ins.join(W.extinguisher().turned("z", 180).at(-1.15, y(17.4)+.052, F+.75))
    ship.term("term_bench", (1.65, y(19.25), F+1.0), "workbench", (-1, 0, 0))
    ship.term("term_lockers", (-1.8, y(18.9), F+1.0), "locker", (1, 0, 0))
    W.light(ship, "shop_a", 1.2, y(19.2), CEIL, False, 1.7, 6, 1.6)
    W.light(ship, "shop_b", -.9, y(19.4), CEIL, True, 1.0, 5)


def settle(w, d=.40):
    """Padded chest seat with two drawers, back at y = 0, facing -Y, standing on z = 0."""
    m = P.box(w-.04, d-.06, .06, DARK, 0, (0, -d/2, .03)).join(P.box(w, d, .32, pal(W.TEAL, .6), .008, (0, -d/2, .22)))
    for x in (-w/4, w/4):
        m.join(fittings.drawer(w/2-.04, .24, pal(W.TEAL, .55), STEEL).at(x, -d-.004, .22))
        m.join(fittings.pad(w/2-.01, d+.02, .09, pal(W.BLUE, .9), .03, .012).at(x, -d/2, .425))
    return m


def mess(ship, sh, kit):
    F, ins = FLOOR, ship.inside
    w = HULL.half_width(22.7, F)-.13
    ins.join(W.boards(3.30, 2*w-.06, .010, "x", 21, .17).turned("z", 90).at(0, y(22.7), F+.001))
    W.against(ship, W.galley(2.0, upper=False), 2.34, y(22.85), F, -90, (2.0, .6, 1.0))
    W.put(ship, W.bunk(W.ORANGE, 2, 1.95), -1.80, y(23.32), F, 0, (.85, 2.0, 1.6))
    W.put(ship, W.table(1.1, .75), -1.10, y(21.62), F, 0, (1.1, .75, .78))
    ins.join(W.mug(W.TEAL).turned("z", 40).at(-.92, y(21.72), F+.762)).join(W.plant(.7, 2).at(-1.42, y(21.50), F+.762))
    W.against(ship, settle(1.05), -2.28, y(21.65), F, 90, (1.05, .42, .47))
    ins.join(W.curtain(-1.0, -.42, 0, F+1.98, F+.30, "#8A4630", 2, rail=(-1.02, 1.0)).turned("z", 90).at(-1.23, y(23.35), 0))
    for e in (-1, 1):                                        # the rail hangs from the ceiling
        ins.join(P.rod((-1.23, y(23.35)+e*.97, F+1.98), (-1.23, y(23.35)+e*.97, CEIL), .011, STEEL, 12)).join(W.flange(.012).turned("x", 180).at(-1.23, y(23.35)+e*.97, CEIL))
    ins.join(sh.plate("mess").at(.35, y(24.4)-.066, 1.18))
    ship.term("term_bunk", (-1.3, y(23.6), F+.7), "bunk", (1, 0, 0))
    ship.term("term_galley", (1.65, y(22.85), F+1.0), "galley", (-1, 0, 0))
    kit["mess", False].box(21.34, -.35, W.extinguisher(), .011)
    W.light(ship, "mess", .2, y(21.9), CEIL, True, 2.0, 6)
    W.light(ship, "mess_b", .4, y(23.6), CEIL, True, 1.7, 5)
    ins.join(W.bulb().turned("x", -90).at(-1.56, y(24.4)-.0505, F+1.02))       # to read by in the lower bunk
    ship.lamp("light_mess_bunk", (-1.56, y(24.05), F+1.02), "#FFC98A", .5, 2.5)
    larder = W.locker(.86, 1.95, .34, pal(W.OCHRE, .6), 2)
    larder.join(printed("patchwork", "w_dues", hold="tape", lean=2).at(-.21, -.3388, 1.33)).join(printed("patchwork", "w_kid", hold="tape", lean=-3).at(.20, -.3388, 1.36))
    W.against(ship, larder, 1.14, y(21.0)+.088, F, 180, (.86, .36, 1.95))
    for k, z in enumerate((F+1.52, F+1.94)):                 # pantry shelves on the forward wall
        ins.join(shelf(1.0, .17).at(1.62, y(24.4)-.086, z))
        x = 1.18
        for j, (r, h, c) in enumerate(((.050, .14, W.CREAM), (.045, .11, W.RUST), (.055, .16, W.GREEN), (.045, .12, W.OCHRE), (.060, .10, W.BLUE), (.050, .15, W.CREAM), (.042, .11, W.TEAL))):
            if (j+k) % 5:
                ins.join(W.tin(r, h, c).at(x+r, y(24.4)-.172, z))
            x += 2*r+.022
    ins.join(printed("patchwork", "w_music", hold="four", lean=-1).at(1.22, y(24.4)-.0515, F+1.20))
    for x, c in ((-1.13, W.BLUE), (-.60, W.OCHRE)):           # coats by the bunk
        ins.join(P.box(.10, .05, .10, "wood", .004, (x, y(24.4)-.085, F+1.62))).join(peg().at(x, y(24.4)-.110, F+1.62)).join(coat(pal(c, .95), .80, 3).at(x, y(24.4)-.125, F+1.60))


def lobby(ship, sh, kit):
    F, ins = FLOOR, ship.inside
    f0, f1, sx, sw = STAIR
    W.stair(ship, (sx, y(f0), F), (sx, y(f1), CAB), sw)
    for k, c in enumerate((W.ORANGE, W.GREEN)):
        W.against(ship, W.locker(.6, 1.9, .42, pal(c, .6)), 2.28, y(26.75+k*.62), F, -90, (.6, .45, 1.9))
    ship.term("term_suits", (1.75, y(27.05), F+1.1), "suit_locker", (-1, 0, 0))
    kit["lobby", False].box(24.78, -.2, W.switchbox())
    ship.term("term_door", (2.2, y(24.78), -.2), "door_entry", (-1, 0, 0))
    # air plant under the high end of the stair, its ducts to the ceiling behind it
    W.against(ship, W.machine(.86, .40, 1.42, pal(W.CREAM), 13, "air"), -1.46, y(27.18), F, 90, (.86, .40, 1.5))
    ship.term("term_air", (-.98, y(27.18), F+.9), "air_plant", (1, 0, 0), 1.5)
    ins.join(W.pipes([(-1.62, y(26.95), F+.30), (-1.62, y(26.95), LOW)], 3, .05, .15, 1, (0, 1, 0)))
    ins.join(W.pipes([(-1.44, y(26.95), F+.35), (-1.62, y(26.95), F+.35)], 3, .05, .15, 1, (0, 1, 0), ends=False))
    W.against(ship, W.shelf(1.3, 1.05, .36, 23, 3), -2.30, y(25.25), F, 90, (1.3, .4, 1.05))
    ins.join(W.boots().turned("z", 90).at(-2.0, y(26.25), F))
    ins.join(W.extinguisher().turned("z", 180).at(1.55, y(24.4)+.052, F+.75))
    W.light(ship, "lobby", .8, y(25.4), LOW, True, .7, 4)
    W.light(ship, "lobby_b", .9, y(27.0), LOW, False, .4, 4, .6)


def nose(ship, sh, kit):
    F, ins, up = FLOOR, ship.inside, LOW-FLOOR
    W.put(ship, W.console(1.5, pal(W.SLATE), seed=8), -.55, y(30.35), F, 0, (1.5, .5, .8))
    for n, dx, a in (("radar", -.36, 12), ("scan", .36, -12)):
        W.screen(ship, n, -.55+dx, y(30.6), F+1.02, 18, a, .44)
    ins.join(W.pilot_seat(STEEL, pal(W.BLUE, .9), "leather").at(-.55, y(29.6), F))
    ship.solid((-.55, y(29.55), F+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_scanner", (-.55, y(29.6), F+.52), (-.55, y(29.68), F+1.24), "scanner")
    W.against(ship, W.machine(.9, .5, 1.7, pal(W.ORANGE), 15, "coil", up), 1.2, y(30.94), F, 0, (.9, .5, 1.8))
    ship.term("term_scanner", (1.2, y(30.3), F+1.0), "scanner", (0, -1, 0))
    W.against(ship, W.shelf(.95, 1.8, .4, 14, 4), 2.20, y(29.85), F, -90, (.95, .45, 1.8))
    W.put(ship, W.bunk(W.GREEN, 1, 1.75), -1.92, y(28.72), F, 0, (.8, 1.8, .7))
    ins.join(W.pipes([(-1.45, y(27.75), LOW-.16), (-1.45, y(30.95), LOW-.16)], 4, .035, .1, 1, (1, 0, 0), wall=(0, 0, .16)))
    kit["nose", False].box(28.02, -.42, W.extinguisher())
    W.light(ship, "nose", .4, y(29.0), LOW, True, 1.5, 5)
    W.light(ship, "nose_b", -.55, y(30.0), LOW, False, .8, 4, .6, 90)


def wheelhouse(ship, sh, hole):
    F, ins = CAB, ship.inside
    f0, f1, sx, sw = STAIR
    s0, s1 = 24.25, 30.15
    X = 1.5
    d = W.Deck(ship)
    # floor with the stairwell; walls are the wheelhouse's own, drawn with the outside
    sd = 24.44                                               # the sheet starts past the mess wall
    ins.join(W.panel((-X, y(sd), F), (1, 0, 0), (0, 1, 0), 2*X, s1-sd, [(hole[2]+X, hole[3]+X, hole[0]-sd, hole[1]-sd)], "deck"))
    for e0, e1 in ((-1.68, -X), (X, 1.68)):                  # on under the walls, or the rooms below show at their foot
        ins.add([(e0, y(sd), F), (e1, y(sd), F), (e1, y(30.6), F), (e0, y(30.6), F)], [(0, 1, 2, 3)], "deck")
    x0, x1, ya, yb = hole[2], hole[3], y(hole[0]), y(hole[1])    # the stairwell is lined between ceiling and floor
    for a, b in (((x0, ya), (x1, ya)), ((x1, ya), (x1, yb)), ((x1, yb), (x0, yb)), ((x0, yb), (x0, ya))):
        low = LOW-(.2 if a[1] == b[1] == yb else .012)       # forward it runs down inside the wall to the nose
        ins.add([(*b, low), (*a, low), (*a, F), (*b, F)], [(0, 1, 2, 3)], pal(W.SLATE, .7))
    for x0, x1, s_0, s_1 in ((-.55, 1.42, 24.45, 27.5), (-1.42, 1.42, 27.85, 28.55)):      # duckboards where people stand
        ins.join(W.boards(x1-x0, s_1-s_0, .014, "x", int(s_0), .15).at((x0+x1)/2, y((s_0+s_1)/2), F+.001))
    d._slab(-X, X, y(s0), y(s1), F-.06, [(hole[2], hole[3], y(hole[0]), y(hole[1]))], "floor")
    ship.room("cockpit", "Wheelhouse", (-1.4, y(s0), F), (1.4, y(s1), CABTOP), 1)
    roof = [(sg*(TOP[i][0]-.05), y(TOP[i][1])+(.05 if i == 0 else 0), CABTOP) for sg, i in ((1, 0), (1, 2), (1, 3), (-1, 3), (-1, 2), (-1, 0))]
    ins.add(roof, [tuple(range(6))[::-1]], "ribbed")
    for sg in (-1, 1):                                       # lining below the windows
        for i in range(3):
            a, b = BASE[i], BASE[i+1]
            k = .06
            q = [(sg*(a[0]-k), y(a[1]), F), (sg*(b[0]-k), y(b[1])-k*(i == 2), F), (sg*(b[0]-k), y(b[1])-k*(i == 2), ZB+.02), (sg*(a[0]-k), y(a[1]), ZB+.02)]
            ins.add(q if sg < 0 else q[::-1], [(0, 1, 2, 3)], "lining")
        ship.solid((sg*1.58, y(27.2), 2.35), (.16, 6.2, 2.3))
        ship.solid((sg*1.3, y(30.6), 2.35), (.8, .5, 2.3), rot("z", sg*30))
        for i in (1, 2):
            ins.join(P.tube([(sg*(BASE[i][0]-.09), y(BASE[i][1]), F), (sg*(BASE[i][0]-.09), y(BASE[i][1]), ZB), (sg*(TOP[i][0]-.09), y(TOP[i][1]), CABTOP)], .04, YELLOW, 14, .05))
    ins.add([(.94, y(31.22), F), (-.94, y(31.22), F), (-.94, y(31.22), ZB+.02), (.94, y(31.22), ZB+.02)], [(3, 2, 1, 0)], "lining")
    ins.add([(-1.6, y(24.08), F), (1.6, y(24.08), F), (1.42, y(24.42), CABTOP+.02), (-1.42, y(24.42), CABTOP+.02)], [(3, 2, 1, 0)], pal(W.TEAL, .7))
    ins.add([(-1.6, y(30.15), F), (1.6, y(30.15), F), (1.0, y(31.25), F+.6), (-1.0, y(31.25), F+.6)], [(0, 1, 2, 3)], DARK)
    ship.solid((0, y(24.15), 2.35), (3.2, .2, 2.4))
    ship.solid((0, y(30.6), 2.35), (3.2, .4, 2.3))
    # the mess below reaches a hand's width under this wall: boxed in, with a shelf on top
    zt, yb = CEIL+.07, y(24.50)
    ins.add([(-1.62, yb, F), (1.62, yb, F), (1.62, yb, zt), (-1.62, yb, zt)], [(3, 2, 1, 0)], pal(W.SLATE, .7))
    ins.join(W.boards(3.06, .44, .03, "x", 5, .15).at(0, yb-.19, zt))
    for x in (-1.36, -.45, .45, 1.36):
        ins.join(P.box(.05, .014, zt-F, STEEL, .002, (x, yb+.006, (zt+F)/2)))
        for zz in np.arange(F+.1, zt, .19):
            ins.join(W._face(W.rivet(.009, .005, DARK)).turned("z", 180).at(x, yb+.013, zz))
    ship.solid((0, yb-.14, (zt+F)/2), (3.1, .28, zt-F))
    # rail round the stairwell, open at the front where the stair arrives
    x1, a = hole[3]+.04, y(hole[0])-.02
    ins.join(P.rail([(x1, y(f1)-.15, F+1), (x1, a, F+1), (-1.42, a, F+1)], .022, YELLOW, floor=F)).join(P.tube([(x1, y(f1)-.15, F+.5), (x1, a, F+.5), (-1.42, a, F+.5)], .014, YELLOW, 10, .08))
    for q in ((x1, y(f1)-.15), (x1, a), (-1.42, a)):
        ins.join(W.flange(.022, YELLOW).at(*q, F))
    ship.solid((x1, (a+y(f1))/2-.1, F+.5), (.05, y(f1)-a-.2, 1.0))
    ship.solid(((x1-1.42)/2, a, F+.5), (x1+1.42, .05, 1.0))
    W.helm(ship, 0, y(29.0), F, lift=.28, style=(YELLOW, pal(W.ORANGE, .9), "leather"))
    # crane driver looks back over the hold; engineer's board on the right
    ins.join(W.seat(STEEL, pal(W.GREEN, .9), "canvas").at(.98, y(27.6), F))
    ship.solid((.98, y(27.55), F+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_crane", (.98, y(27.6), F+.52), (.98, y(27.68), F+1.24), "engineer")
    W.put(ship, W.console(.8, pal(W.OCHRE), seed=19), 1.0, y(28.3), F, 0, (.8, .5, .8))
    W.screen(ship, "crane", 1.0, y(28.5), F+.95, 24, 0, .34)
    ship.term("term_crane", (.75, y(28.1), F+.8), "crane", (0, -1, 0))
    W.against(ship, W.machine(1.1, .34, 1.35, pal(W.CREAM), 21, "power"), 1.42, y(25.5), F, -90, (1.1, .34, 1.4))
    ship.term("term_power", (.98, y(25.5), F+1.0), "power", (-1, 0, 0))
    ins.join(W.plant(.8, 3).at(1.24, y(25.25), F+1.35))
    # what hangs in every cab, a mug in its holder, coat hooks and strips on the back wall
    ins.join(P.rod((-.5, y(29.6), CABTOP), (-.5, y(29.6), CABTOP-.17), .003, BLACK, 8)).join(P.slab(P.rounded(.09, .12, .03), -.006, .006, pal(W.ORANGE)).turned("x", 90).at(-.5, y(29.6), CABTOP-.23)).join(P.cyl(.012, .02, STEEL, 12).at(-.5, y(29.6), CABTOP-.02))
    lean = lambda z: y(24.08+.34*(z-F)/(CABTOP+.02-F))+.004
    for x in (-1.0, 0, 1.0):
        ins.join(P.box(.05, .012, 1.32, STEEL, .002).moved(P.between((x, lean(F+1.46), F+1.46), (x, lean(F+2.12), F+2.12))))
    z = F+1.62
    ins.join(P.box(.80, .022, .09, pal("#6B4F33", .8), .006, (.5, lean(z)+.014, z)))
    for x in (.18, .39, .61, .82):
        ins.join(P.tube([(x, lean(z)+.02, z+.01), (x, lean(z)+.085, z-.005), (x, lean(z)+.095, z+.04)], .007, STEEL, 10, .02))
    ins.join(W.extinguisher().turned("z", 180).at(-.35, lean(F+1.05)+.012, F+.86))
    W.light(ship, "cab_a", .2, y(26.2), CABTOP, True, .6, 4)
    W.light(ship, "cab_b", 0, y(28.4), CABTOP, False, .35, 4, .7, 90)
