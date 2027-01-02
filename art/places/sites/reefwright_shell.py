"""The Reefwright shell: a station you can walk from the harbour mouth to the keeper's room.

Origin on the axis of the spiral, floor at y=0. The mouth is at angle 0 and opens towards +Z.
Angles grow into the shell, one full turn being 360. Rooms, by angle:
    harbour 0-90, market 90-158, mending floor 158-203, garden 203-270, clinic 270-315,
    bunks 315-383, galley 383-450, rib passage 450-540, keeper 540-608. Older chambers are sealed.
New chambers grow at the mouth, so the harbour is the newest room ("new_chamber" in data/characters/setting)
and people sleep further in ("old_chambers").
A short cut joins the market to the rib passage, where the two turns of the shell touch.
Weight comes from powered floor plates, as in the home hangar.
The lifts and ship desks for the hangars stand in the harbour, and the stack they serve hangs behind the shell on grown stems.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import array
from ..kits import concourse as cc
from ..kits import reefwright as rf
from ..kits.reefwright_rooms import Across
from . import reefwright_shell_rooms as rooms
from ..kits.reefwright import BONE, FLOOR_W, GROW, LIFT, R0, STEP, radius, spot
from ..kits.station import KIT as STATION

# name, first step, last step + 1, inside look, ambient colour
ROOMS = [("harbour", 0, 4, "harbour", "#C9B48E"), ("market", 4, 7, "hall", "#8C9088"), ("mending", 7, 9, "hall", "#8C9088"),
         ("garden", 9, 12, "hall", "#84958C"), ("clinic", 12, 14, "pass", "#8E9A9C"), ("bunks", 14, 17, "hall", "#8C8A80"),
         ("galley", 17, 20, "hall", "#8C8A80"), ("passage", 20, 24, "pass", "#7F8C90"), ("keeper", 24, 27, "pass", "#7F8C90")]
LAST = 27          # first sealed step
TURNS = 48         # steps drawn in all
CUT = (5, 21)      # market and passage steps joined by the short cut
CUT_W, CUT_H = 2.2, 2.6
STACK = (-32.0, -26.0, -88.0)      # the hangars: behind the shell, away from the mouth
DOORS = {}         # wall between two rooms: (angle, width, height, thickness, seed)
TABLES = ((111, -3.4), (113, 3.6), (135, 3.2), (136.5, -3.4))      # market tables: (angle, metres out)
BERTH, BERTH_YAW = 29, 202  # where a Tern stands, and the heading that takes it straight out clear of the walls


def mid(i):
    return STEP * (i + 0.5)


def half(deg):
    """Half floor width at an angle."""
    return FLOOR_W * radius(deg)[1]


def shell(p):
    for i in range(TURNS):
        s, yaw = GROW ** i, STEP * i
        room = next((r for r in ROOMS if r[1] <= i < r[2]), None)
        if i in CUT:
            side = 1 if i == CUT[0] else 0
            R, r = radius(mid(i))
            hole = (side, CUT_W / 2 / (R + (1 if side == 0 else -1) * FLOOR_W * r), CUT_H / s)
            m = Mesh()
            m.merge(rf.shell(Mesh(), hole=hole, seed=i), rot=ry(yaw), scale=s)
            m.merge(rf.skin(Mesh(), room[3], hole), rot=ry(yaw), scale=s)
            p.own_mesh(f"cut_step_{i}", m)
        else:
            p.put(f"rf_shell_{'abc'[i % 3]}", (0, -rf.DEEP * s, 0), yaw, scale=s, solid=i < LAST, group="hull")
            if room:
                p.put({"harbour": "rf_skin_harbour", "hall": "rf_skin", "pass": "rf_skin_pass"}[room[3]], yaw=yaw, scale=s)
        if i == LAST:  # the sealed wall is dished: wall and floor run on behind it
            p.put("rf_skin_pass", yaw=yaw, scale=s)
            p.put("rf_floor", yaw=yaw, scale=s, solid=False)
        if room:
            p.put("rf_floor_harbour" if room[0] == "harbour" else "rf_floor", yaw=yaw, scale=s)
        elif i > LAST and i % 2 == 0:  # sealed chambers, clear of the sealed wall: a box for every two steps
            R, r = radius(yaw)
            p.collide((1.5 * r, 1.6 * r, R * 0.70), spot(yaw, 0, LIFT * r), ry(yaw))
    p.put("rf_lip", (0, -rf.DEEP, 0), group="hull")
    p.put("rf_whisker", (0, 1.7 - rf.DEEP, 0), group="hull")
    eye = Mesh()  # the boss that closes the eye of the spiral, and carries the whiskers
    eye.lathe(rf.SHELL, [(0.6, -1.6), (1.5, -1.3), (2.3, -0.5), (2.6, 0.3), (2.3, 1.0), (1.7, 1.45), (1.2, 1.7), (0, 1.75)], seg=48, color=rf.BONE_DIM, crease=80)
    p.own_mesh("eye", eye)


def doors(p):
    """Walls between rooms, each with a scallop that rolls aside."""
    for n, (name, a, *_), prev in zip(range(1, 99), ROOMS[1:], ROOMS):
        deg = STEP * a
        w, h = {"market": (4.4, 4.2), "mending": (3.6, 3.6)}.get(name, (2.2, 2.6))
        R, r = radius(deg)
        t = 0.6 if w > 3 else 0.4
        p.own_mesh(f"wall_{name}", Mesh().merge(rf.septum(Mesh(), r, w, h, t, n), spot(deg), ry(deg)), far=1500 if name == "market" else 400, indoors=True)
        X, Z = ry(deg)[:, 0], ry(deg)[:, 2]
        DOORS[name] = deg, w, h, t, n
        side, k = Across(*DOORS[name], 1), t + 0.12
        back = lambda x: k - (side.base(np.array(x), np.array(h + 0.38)) - spot(deg)) @ Z      # how far behind the rail the dished wall is
        track = rf.rail(Mesh(), w, h, back)
        rf.jamb(track, w, h, n, 0.10 - k, -0.125)
        p.own_mesh(f"rail_{name}", Mesh().merge(track, spot(deg) + Z * k, ry(deg)), far=60)
        p.moving(f"door_{name}", "door", rf.leaf(Mesh(), w, h, n), spot(deg) + Z * (t + 0.12), X * (w + 0.55), 1.4 if w > 3 else 0.9,
                 yaw=deg, radius=3.0 if w > 3 else 2.2, use_at=spot(deg))
    deg = STEP * LAST
    end = rf.septum(Mesh(), radius(deg)[1], 1.8, 2.1, 0.4, 40)
    end.merge(rf.leaf(Mesh(), 1.8, 2.1, 40), (0, 0, 0.3))
    DOORS["sealed"] = deg, 1.8, 2.1, 0.4, 40
    p.own_mesh("wall_sealed", Mesh().merge(end, spot(deg), ry(deg)), far=400, indoors=True)


def short_cut(p):
    """Tunnel through the two touching walls, market to passage."""
    deg = mid(CUT[0])
    (Ra, ra), (Rb, rb) = radius(deg), radius(deg + 360)
    H = rf._mouth(CUT_W, CUT_H, seed=9)
    wall = lambda y, r: r * np.sqrt(1 - (np.clip(y / r, 0, None) - LIFT) ** 2)
    x1, x0 = Ra - wall(H[:, 1], ra), Rb + wall(H[:, 1], rb)  # market end, passage end
    m = Mesh()

    def at(U, V):
        k = V.astype(int)
        x = (x0[k] - 0.15) * (1 - U) + (x1[k] + 0.15) * U
        return np.stack([x, H[k, 1], H[k, 0]], -1)
    tone = lambda U, V: (0.55 + 0.1 * np.sin(U * 9))[..., None] * np.array([0.95, 1, 1])
    rf.surf(m, "blue_grey", at, np.linspace(0, 1, 7), np.arange(33), lambda U, V: np.stack([at(U, V)[..., 0], 0 * U + 1.2, 0 * U], -1), True, color=tone)
    for x in (x0 - 0.1, x1 + 0.1):
        rim = np.column_stack([x, H[:, 1], H[:, 0]])
        rim[0, 1] = rim[-1, 1] = -0.1
        rf.vine(m, rf.SHELL, rim, 0.27, 24, BONE, exact=True)
    t = np.gradient(H, axis=0)
    n = np.column_stack([t[:, 1], -t[:, 0]]) / np.linalg.norm(t, axis=1, keepdims=True)
    n *= np.sign(((np.array([0, 1.2]) - H) * n).sum(1))[:, None]
    for mat, d, r, c in (("steel_dark", 0.004, 0.030, 0.5), ("screen_lit", 0.034, 0.016, 1.0)):
        q = H + n * d
        rf.vine(m, mat, np.column_stack([(x0 + x1) / 2, q[:, 1], q[:, 0]]), r, 9, c, exact=True)
    a, b = x0[0] - 0.6, x1[0] + 0.6
    m.box("blue_grey", (b - a, 0.3, CUT_W + 0.5), ((a + b) / 2, -0.155, 0), bevel=0)
    m.collide((b - a + 2.4, 0.4, CUT_W + 6), ((a + b) / 2, -0.2, 0))       # laps well under both floors, or people drop into the keel
    for s in (-1, 1):
        m.collide((b - a, 3.2, 0.3), ((a + b) / 2, 1.6, s * (CUT_W / 2 + 0.15)))
        for x in (x0[2] - 0.1, x1[2] + 0.1):  # the round rim at each end
            m.collide((0.46, 2.1, 0.5), (x, 1.05, s * (CUT_W / 2 + 0.05)))
    m.collide((b - a, 0.3, CUT_W + 0.6), ((a + b) / 2, CUT_H + 0.17, 0))
    # walls beside the doorway, in place of the row left out of the two shell steps
    for R, r, s in ((Ra, ra, -1), (Rb, rb, 1)):
        top = r * (LIFT + math.sin(rf.FLOOR_A + (math.pi - 2 * rf.FLOOR_A) / rf.ROWS))
        x = R + s * FLOOR_W * r
        L = abs(x) * math.radians(STEP) / 2 + 0.5
        for q in (-1, 1):
            e = ry(q * STEP / 4)
            c = CUT_W / 2 + 0.15
            m.collide((0.4, top, L - c), e @ np.array([x + s * 0.35, 0, 0]) * [1, 0, 0] + [0, top / 2, -q * (L + c) / 2], e)
        if top > CUT_H:
            m.collide((0.4, top - CUT_H, 2 * L), (x + s * 0.6, (top + CUT_H) / 2, 0))
    p.own_mesh("short_cut", Mesh().merge(m, rot=ry(deg)))


def furnish(p):
    def put(piece, deg, x, face, **k):
        """face: 'in' looks at the middle of the tube from either side, 'out' to the mouth, or degrees."""
        yaw = {"in": deg - 90 if x > 0 else deg + 90, "mouth": deg, "back": deg + 180}.get(face, face)
        p.put(piece, spot(deg, x), yaw, **k)

    def use(name, kind, deg, x, label, radius=1.8):
        p.point(name, kind, spot(deg, x), radius, label=label)

    # harbour
    p.put("rf_pad_ring", spot(BERTH, 0, 0.004), BERTH_YAW)
    for d, x in ((10, 14.8), (47, 13.0), (17, -14.4), (50, -13.0)):
        put("rf_arm", d, x, "in", scale=1.0)
    for i, d in enumerate((56, 61.3, 86.3)):      # either side of the lifts
        put("rf_gourd", d, half(d) - 2.6, "in", scale=1.15 - 0.08 * i)
    put("rf_screen_fuel", 65.3, half(65.3) - 3.2, "in")
    use("term_fuel", "terminal", 65.3, half(65.3) - 4.2, "Fuel")
    put("rf_screen_ship", 57, -half(57) + 2.4, "in")
    use("term_ship", "terminal", 57, -half(57) + 3.4, "Ship")
    for d, x, c, y in ((42, -11, "white", 0), (42, -12.5, "teal", 0), (45.5, -11.5, "white", 0), (42, -11.7, "white", 1.25), (53, -12.6, "teal", 0), (45, -13.2, "white", 0)):
        p.put(f"pr_crate_{c}", spot(d, x, y), d + 7 * x)
    put("rf_scale_stack", 52, -9.5, "in")

    # market
    goods = [("term_shop", 101.25, 8.4, "Shop"), ("term_outfitter", 146.25, 7.6, "Suits and clothes"), ("term_tea", 101.25, -8.4, "Tea and food"),
             ("term_trade", 146.25, -7.4, "Trade desk"), ("term_parts", 123.75, 8.2, "Ship parts")]
    kinds = {"term_shop": ("", ""), "term_outfitter": ("_outfit", "_cloth"), "term_tea": ("_tea", "_food"), "term_trade": ("_trade", ""), "term_parts": ("_parts", "_parts")}
    for name, d, x, label in goods:
        put("rf_stall" + kinds[name][0], d, x, "in")
        put("rf_niches" + kinds[name][1], d, x + math.copysign(2.6, x), "in")
        use(name, "terminal", d, x - math.copysign(1.7, x), label)
    for x, page in ((-5.0, "_contracts"), (5.0, "")):      # side on to the way in, so that nobody comes upon their backs
        put("rf_screen" + page, 96, x, "in")
    use("term_jobs", "terminal", 96, 3.9, "Jobs")
    use("term_contracts", "terminal", 96, -3.9, "Contracts")
    put("rf_pool", 123.75, 0, "mouth")
    for (d, x), laid in zip(TABLES, ("", "_meal", "_game", "")):
        put("rf_table" + laid, d, x, "mouth")
        for a in (20, 140, 260):
            p.put("rf_stool", spot(d, x) + ry(a + d) @ np.array([1.15, 0, 0]), a)

    for d, x in TABLES:      # one cluster of lamps over each table
        r = radius(d)[1]
        k = (1 + LIFT) * r / 19.6
        roof = r * (LIFT + math.sqrt(1 - (x / r) ** 2))  # the stem ends in the roof
        p.put("rf_lantern", spot(d, x, roof + 0.25 - 8.1 * k), d * 5, scale=k)

    # mending floor
    for d, x in ((168, 8.0), (190, 7.3), (180, -7.2)):
        put("rf_bench", d, x, "in")
    use("term_repair", "terminal", 168, 6.4, "Repairs")
    put("rf_arm", 172, -7.6, "in", scale=0.55)
    put("rf_arm", 197, -6.2, "in", scale=0.5)
    for d, x in ((163, -7.8), (184, 8.0), (197, 6.8)):
        put("rf_scale_stack", d, x, "in")
    put("rf_niches_parts", 176.5, 9.2, "in")
    for d, x in ((188, -2.8), (191.5, -3.6)):
        p.put("pr_crate_teal", spot(d, x), d + 20)

    # garden
    for d, x, s in ((211, 5.2, 1.0), (222, -4.9, 0.9), (234, 4.8, 1.05), (247, -4.4, 0.85), (258, 4.3, 0.95)):
        put("rf_pool", d, x, d * 3, scale=s)
    for d, x in ((216, -5.5), (229, -6), (241, 6.5), (252, 6.2), (264, -4)):
        put("rf_stool", d, x, "mouth")

    # clinic
    for d in (276.5, 287, 298, 308.5):
        put("rf_medbed", d, half(d) - 2.9, "in")
    use("bed_clinic", "bed", 287, half(287) - 4.0, "Medical bed", 1.5)
    put("rf_niches_clinic", 283, -half(283) + 2.0, "in")
    put("rf_niches_clinic", 304, -half(304) + 2.0, "in")
    put("rf_screen_clinic", 293.5, -half(293) + 2.0, "in")
    use("term_clinic", "terminal", 293.5, -half(293) + 3.0, "Clinic")

    # bunks
    n, beds = 0, []
    for i in (14, 15, 16):
        for d, sx in ((mid(i), 1), (mid(i), -1)):
            x = sx * (half(d) - (1.35 if sx > 0 else 2.2))
            put("rf_bunk", d, x, "in")
            n += 1
            beds.append((d, x))
            use(f"bed_{n}", "bed", d, x - sx * 1.1, "Sleep", 1.4)
    for d, laid in ((337.5, "_game"), (360, "")):
        put("rf_table" + laid, d, 0, "mouth")
        for x in (-1.05, 1.05):
            put("rf_stool", d, x, "mouth")

    # galley
    put("rf_counter", 393, half(393) - 2.6, "in")
    put("rf_niches_food", 393, half(393) - 0.9, "in")
    use("term_galley", "terminal", 393, half(393) - 3.9, "Hot meals")
    for d, x, laid in ((410, 2.9, "_meal"), (424, -2.4, ""), (438, 2.6, "_meal")):
        put("rf_table" + laid, d, x, "mouth")
        for a in (30, 150, 270):
            p.put("rf_stool", spot(d, x) + ry(a + d) @ np.array([1.1, 0, 0]), a)
    put("rf_niches_food", 405, -half(405) + 0.8, "in")

    # rib passage
    for i in range(20, 24):
        for sx in (-1, 1):
            if i == CUT[1] and sx > 0:
                continue
            put("rf_stool", mid(i), sx * (half(mid(i)) - 0.75), "in")

    # keeper
    put("rf_console", 590, 0.0, "mouth")
    use("term_keeper", "terminal", 590 - 7, 0, "Traffic and station control", 2.0)
    put("rf_stool", 580, 0.1, "mouth")
    put("rf_bunk", 556, half(556) - 1.1, "in")
    put("rf_niches", 562, -half(562) + 0.6, "in")
    return beds


def along(deg, side, off):
    """(floor point, yaw into the room) `off` metres in from where the harbour floor meets its wall, side 1 outside, -1 inside.
    The wall is a spiral, so the yaw follows it and not the circle."""
    a, b = (spot(d, side * (half(d) - off)) for d in (deg - 1, deg + 1))
    t = b - a
    n = np.array([t[2], 0.0, -t[0]]) / np.linalg.norm(t)
    if n @ (spot(deg) - spot(deg, side * half(deg))) < 0:
        n = -n
    return spot(deg, side * (half(deg) - off)), math.degrees(math.atan2(n[0], n[2]))


def stem(m, pts, fat, thin, seg, windows=0, solid=True):
    """A grown way through the points of a Bezier curve: swollen where it leaves the shell and where it takes hold, ringed as it grew."""
    t = np.linspace(0, 1, 49)[:, None]
    a, b, c, d = (np.asarray(q, float) for q in pts)
    path = (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
    u = t[:, 0]
    size = thin + (fat - thin) * np.abs(2 * u - 1) ** 2.4
    rings = 1 + 0.09 * np.clip(np.sin(u * math.pi * 18), 0, 1) ** 6
    rf.vine(m, rf.SHELL, path, size * rings, seg, (0.80, 0.78, 0.72), exact=True)
    for k in (9, 21, 33, 45):      # collars of darker growth
        rf.vine(m, rf.SHELL, path[k - 1:k + 2], size[k - 1:k + 2] * np.array([1.08, 1.2, 1.08]), seg, rf.BONE_DIM, exact=True)
    turn = np.linspace(0, 2.4, len(u))
    for s in (0, math.pi):      # two sinews wound round it
        tan = np.gradient(path, axis=0)
        tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        x = np.cross(tan, [0, 1.0, 0])
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        y = np.cross(x, tan)
        off = x * np.cos(turn + s)[:, None] + y * np.sin(turn + s)[:, None]
        rf.vine(m, "steel_dark", path + off * (size * 1.08)[:, None], 0.09 * thin, 6, exact=True)
    for k in range(windows):      # amber lights down both flanks
        i = int(8 + 32 * (k + 0.5) / windows)
        x = np.cross(path[i + 1] - path[i - 1], [0, 1.0, 0])
        x /= np.linalg.norm(x)
        for s in (-1, 1):
            q = path[i] + x * s * size[i] * 0.96
            m.sphere(rf.SHELL, 0.24 * thin, q, 14, 8, color=rf.BONE)
            m.sphere("lamp_amber", 0.18 * thin, q + x * s * 0.1 * thin, 12, 7)
    if solid:
        for i in range(0, 48, 4):
            v = path[i + 4] - path[i]
            z = v / np.linalg.norm(v)
            x = np.cross([0, 1.0, 0], z)
            x /= np.linalg.norm(x)
            wide = 1.6 * float(size[i:i + 5].max())
            m.collide((wide, wide, np.linalg.norm(v) + 0.3), (path[i] + path[i + 4]) / 2, np.column_stack([x, np.cross(z, x), z]))


def hangars(p):
    """The stack of hangars behind the shell, the stems that hold it, and the lifts and ship desks for it in the harbour."""
    array.stack(p, STACK, 0)
    x0, y0, z0 = STACK
    back = z0 + array.BACK

    def skin(deg, y):      # a point just inside the outside of the shell, and the way out of it
        R, r = radius(deg)
        ph = math.asin(y / r - LIFT)
        n = ry(deg) @ [math.cos(ph), math.sin(ph), 0]
        return spot(deg, r * math.cos(ph), y), n

    m = Mesh()
    for deg, y, px, py, fat, thin, win in ((72, 6, 48, 32, 4.6, 2.7, 5), (99, 6, 16, 32, 4.4, 2.6, 5),
                                            (74, 19, 48, 68, 2.4, 1.1, 0), (101, 18, 16, 68, 2.4, 1.1, 0),
                                            (76, -6, 48, -5, 2.2, 1.0, 0), (96, -6, 16, -5, 2.2, 1.0, 0)):
        a, n = skin(deg, y)
        end = np.array([x0 + px, y0 + py, back])
        reach = 0.45 * np.linalg.norm(end - a)
        stem(m, (a, a + n * reach, end + [0, 0, reach], end), fat, thin, 22 if win else 12, win)
        m.sphere(rf.SHELL, fat * 1.05, end + [0, 0, 0.4], 20, 12, color=rf.BONE_DIM)
    p.own_mesh("stack_stems", m, far=0.0)

    # the lifts, against the outer wall, with ribs grown up between the cars and over them into the wall
    at, yaw = along(76, 1, array.DEEP + 0.5)
    array.lifts(p, at, yaw, n=4)
    X, Z = ry(yaw)[:, 0], ry(yaw)[:, 2]
    m = Mesh()
    for k in range(5):
        x = (k - 2) * array.PITCH
        foot = at + X * x + Z * 0.16
        over = [foot, foot + [0, 2.5, 0], foot + [0, 3.25, 0] - Z * 0.4, foot + [0, 3.55, 0] - Z * 2.0, foot + [0, 3.2, 0] - Z * 4.4]
        rf.vine(m, rf.SHELL, over, [0.15, 0.11, 0.13, 0.17, 0.28], 12, rf.BONE)
        m.sphere("lamp_amber", 0.09, foot + [0, 2.62, 0] + Z * 0.12, 12, 8)
        m.collide((0.26, 2.9, 0.26), foot + [0, 1.45, 0], ry(yaw))
    brow = [at + X * x + Z * 0.12 + [0, 3.08 + 0.28 * abs(math.sin(x / array.PITCH * math.pi)), 0] for x in np.linspace(-6, 6, 33)]
    rf.vine(m, rf.SHELL, brow, 0.13, 12, rf.BONE, exact=True)
    rf.vine(m, "screen_lit", [q - [0, 0.16, 0] for q in brow], 0.022, 6, exact=True)
    for x in (-6.0, 0.0, 6.0):
        p.light(at + X * x * 0.7 + Z * 1.6 + [0, 3.4, 0], "#FFD9A6", 3.0, 7.5, far=60)

    # the ship desks along the inner wall, each in a niche of two stems
    for n in range(6):
        d = 64.2 + 4.1 * n
        q, w = along(d, -1, 1.1)
        array.desk(p, n + 1, q, w)
        X, Z = ry(w)[:, 0], ry(w)[:, 2]
        for s in (-1, 1):
            foot = q + X * s * 0.80 + Z * 0.12
            rf.vine(m, rf.SHELL, [foot, foot + [0, 1.5, 0], foot + [0, 2.45, 0] + Z * 0.08, foot + [0, 2.72, 0] + Z * 0.3 - X * s * 0.45, foot + [0, 2.6, 0] + Z * 0.5 - X * s * 0.78],
                    [0.11, 0.08, 0.07, 0.055, 0.04], 9, rf.BONE)
        m.sphere("lamp_amber", 0.07, q + Z * 0.62 + [0, 2.56, 0], 12, 8)
        if n % 2 == 0:
            p.light(q + Z * 1.3 + [0, 2.9, 0], "#FFD9A6", 1.6, 5.0, far=50)
    p.own_mesh("stack_hall", m, far=150)

    array.arrive(p, [(*spot(d, x), d + 180) for d in (78.0, 80.6) for x in (-3.0, -1.8, -0.6, 0.6, 1.8, 3.0)])


def light(p):
    for i, d in enumerate((-2, 20, 44, 72)):
        r = radius(d)[1]
        p.light(spot(d, 0, 1.12 * r), "#FFEBCF", 26.0, 2.6 * r, shadow=i in (1, 3), far=500)
    for name, a, b, look, _ in ROOMS[1:]:
        for i in range(a, b):
            r = radius(mid(i))[1]
            c = "#FFE2BC" if name in ("market", "bunks", "galley") else "#DDEBF2"
            p.light(spot(mid(i), 0, 1.05 * r), c, 2.0 + 0.75 * r, 2.2 * r, shadow=i in (5, 8, 22), far=70)
            p.light(spot(mid(i) + STEP / 2, 0, 0.45 * r), c, 0.7 + 0.22 * r, 1.7 * r, far=60)
    for d, x in ((101.25, 8.4), (146.25, 7.6), (101.25, -8.4), (146.25, -7.4), (123.75, 8.2)):
        p.light(spot(d, x - math.copysign(0.4, x), 2.2), "#FFC98A", 2.0, 6, far=50)
    for d, x in TABLES:      # and the pool of light they throw
        p.light(spot(d, x, 3.6), "#FFB468", 26.0, 7.0, spot=36, far=60)
    for name, a, b, look, amb in ROOMS:
        P = np.array([spot(d, x, y * radius(d)[1]) for d in np.linspace(STEP * a, STEP * b, 9) for x in (-half(d), half(d)) for y in (0, 1 + LIFT)])
        lo, hi = P.min(0), P.max(0)
        p.probe((lo + hi) / 2, hi - lo, amb, 0.3)


def build():
    p = Place("reefwright_shell", [rf.KIT, STATION, array.KIT, cc.KIT])
    shell(p)
    doors(p)
    short_cut(p)
    rooms.furnish_all(p, DOORS, furnish(p))
    p.spawn("new_chamber", spot(66, -4), 66)
    hangars(p)
    light(p)
    p.spawn("ship_tern", spot(BERTH), BERTH_YAW)
    p.spawn("market", spot(97, 0), 97)
    p.spawn("old_chambers", spot(326, 0), 326)
    p.spawn("npc_keeper", spot(585, 1.2), 585 + 180)
    p.spawn("npc_mender", spot(171, 9.0), 171 + 90)
    p.spawn("npc_tea", spot(101.25, -9.4), 101.25 + 180 + 90)
    # weight and air: a box round the harbour, one round the rest. They stop at the mouth.
    P = np.array([spot(d, x * 1.06 * radius(d)[1]) for d in range(92, 610, 6) for x in (-1, 1)])
    lo, hi = P.min(0) - 0.5, P.max(0) + 0.5
    for n, at, size in (("harbour", (41, 11.5, -26), (48, 29, 60)), ("rooms", ((lo[0] + hi[0]) / 2, 9, (lo[2] + hi[2]) / 2), (hi[0] - lo[0], 24, hi[2] - lo[2]))):
        p.volume(f"gravity_{n}", "gravity", at, size, (0, -9.81, 0))
        p.volume(f"interior_{n}", "interior", at, size)
    p.volume("pad_harbour", "pad", spot(BERTH, 0, 6), (26, 12, 42))
    p.volume("keep_clear", "keep_clear", (R0, 10, 45), (50, 50, 70))
    v = lambda n, d0, x0, y0, d1, x1, y1, f=80: p.view(n, spot(d0, x0, y0), spot(d1, x1, y1), f)
    p.view("outside", (30, 92, 78), (4, -2, -4), 58)
    p.view("top", (-60, 80, -50), (2, 0, 0), 58)
    p.view("mouth", (60, 20, 52), (33, 5, -18), 65)
    v("lifts", 71, -6, 1.65, 78, 11, 1.5, 82)
    p.view("stack", (150, 55, 70), (-25, 0, -110), 60)
    v("harbour", 84, -4, 1.7, 30, 2, 5)
    v("market", 93.5, 0, 1.7, 124, 1, 2.6)
    v("mending", 160, 0, 1.7, 186, 1, 2)
    v("garden", 205, -1.5, 1.7, 236, 0.5, 1.8)
    v("clinic", 272, 0, 1.7, 296, 1.5, 1.6)
    v("bunks", 318, 0, 1.7, 345, 0.8, 1.5)
    v("galley", 385, 0, 1.7, 415, 0.5, 1.6)
    v("passage", 452, 0, 1.65, 482, 0.6, 1.7)
    v("keeper", 543, 0, 1.65, 580, 0.2, 1.5)
    v("cut", 124, -5.5, 1.7, 124, -20, 1.6)
    return p
