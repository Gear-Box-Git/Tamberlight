"""The Ledges: a clinic on Oru. Not switched on.

Rooms cut into the foot of a cliff in three storeys, each with an open gallery in front. Stairs run along the face
and a stretcher lift runs up the end. People can breathe here, so the doors are plain doors.
Origin on the land at the foot of the face. The yard is towards -Z, the cliff towards +Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION


# Where it stands. Heading is the way -Z looks: away from a cliff 260 m high. World code reads data/world, not this.
SITE = {"body": "oru", "lat": 39.75, "lon": -78.75, "heading": 0.0, "elevation": 226.6, "footprint": 62.0}
SAND = np.array([1.0, 0.94, 0.88])
LOW, MID, TOP = (-18, 0, 18), (-9, 9), (-18, 0, 18)     # x of the doors on each storey


SAGE, OCHRE, BLUE, ROSE = "#6F8F80", "#B08A4E", "#5C7484", "#9A6450"


class Walls:
    """Things fixed to the walls of one room. `side` is w, e, n (by the arch) or s (the far wall), and `a` runs along it:
    along z for w and e, along x for n and s. The mesh is in the place's own axes."""
    FACE = {"w": 90, "e": -90, "n": 0, "s": 180}

    def __init__(self, p, m, o, half):
        self.p, self.m, self.o, self.half = p, m, np.asarray(o, float), half

    def at(self, side, a, y=0.0, off=0.0):
        d = self.half - off
        return self.o + {"w": (-d, y, a), "e": (d, y, a), "n": (a, y, -d), "s": (a, y, d)}[side]

    def put(self, name, side, a, off=0.05, **k):
        self.p.put(name, self.at(side, a, 0, off), self.FACE[side], **k)

    def fix(self, draw, side, a, y, *args, off=0.0, **k):
        draw(self.m, self.at(side, a, y, off), self.FACE[side], *args, **k)

    def boards(self, sides, color, arch=2.3, high=1.06):
        """Painted boards to waist height under a timber rail. They stop short of the arch."""
        h = self.half
        for side in sides:
            for a, b in ((-h + 0.03, -arch), (arch, h - 0.03)) if side == "n" else ((-h + 0.03, h - 0.03),):
                n = round((b - a) / 0.2)
                w = (b - a) / n
                self.m.box("timber_dark", (b - a, high - 0.02, 0.016), self.at(side, (a + b) / 2, high / 2, 0.006), ry(self.FACE[side]), bevel=0, color=0.6)  # dark joints
                for i in range(n):
                    c = np.asarray(B._rgb(color)) * (0.92 + 0.12 * ((i * 7 + len(side)) % 5) / 4)
                    self.m.box("white", (w - 0.008, high - 0.1, 0.018), self.at(side, a + w * (i + 0.5), 0.1 + (high - 0.1) / 2, 0.011), ry(self.FACE[side]), bevel=0.003, color=c, skip="-z-y+y")
                for y, t, d, k in ((0.055, 0.11, 0.026, "timber_dark"), (high + 0.02, 0.05, 0.036, "timber"), (high - 0.05, 0.1, 0.008, "timber_dark")):
                    self.m.box(k, (b - a, t, d), self.at(side, (a + b) / 2, y, d / 2), ry(self.FACE[side]), bevel=0.004)

    def grab_rail(self, side, a, b, y=0.86):
        """A rail to walk along with a bad leg, on brackets, its ends turned back to the wall."""
        r = lambda s, d: self.at(side, s, y, d)
        self.m.tube("timber_pale", [r(a, 0.02), r(a, 0.065), r(a + 0.02, 0.085), r(b - 0.02, 0.085), r(b, 0.065), r(b, 0.02)], 0.019, 12)
        for s in np.linspace(a, b, max(3, round((b - a) / 0.9) + 1))[1:-1]:
            self.m.tube("steel_satin", [r(s, 0.02), r(s, 0.085)], 0.009, 8)

    def quilt(self, side, a, y, w, h, i):
        """A quilt hung to be looked at, from a pole on two pegs."""
        r = lambda s, d, e=0.0: self.at(side, s, y + h / 2 + 0.03 + e, d)
        self.m.rod("timber_dark", r(a - w / 2 - 0.09, 0.05), r(a + w / 2 + 0.09, 0.05), 0.014, seg=14, caps=True)
        for s in (a - w / 2 - 0.04, a + w / 2 + 0.04):
            self.m.rod("timber", r(s, 0.0, -0.016), r(s, 0.075, -0.016), 0.01, seg=10, caps=True)
        B.quilt(self.m, w, h, self.at(side, a, y, 0.04), ry(self.FACE[side]) @ rx(90), B.QUILTS[i % len(B.QUILTS)], seed=i)

    def board(self, side, a, sheets, y=1.72):
        n = len(sheets)
        self.fix(pb.notice_board, side, a, y, sheets, cols=max(3, math.ceil(n / 2)) if n > 3 else n, w=0.16 + 0.31 * (max(3, math.ceil(n / 2)) if n > 3 else n), h=0.84 if n > 3 else 0.5, off=0.0)

    def sheet(self, side, a, kind, name, y=1.62):
        self.m.printed(kind, name, at=self.at(side, a, y, 0.002), rot=ry(self.FACE[side]), hold="two")


def furnish(p, m, o, t):
    """What makes each room somebody's: boards on the walls, things to look at and a place to sit."""
    small = t in ("STAFF", "GUESTS")
    r = Walls(p, m, o, 3.0 if small else 4.0)
    plant = lambda x, z, i: (pb.planter(m, r.o + [x, 0, z], 50 * i, 0.27, 0.42, 0.7, i, 24, ("#A65E3C", "#C9B295", "#4B6076")[i % 3]), p.collide((0.55, 0.9, 0.55), r.o + [x, 0.45, z]))
    if "WARD" in t:
        quiet = t == "QUIET WARD"
        r.boards("wens", BLUE if quiet else SAGE)
        r.grab_rail("e", -3.3, 1.5)
        r.grab_rail("w", -0.4, 1.5)
        r.quilt("e", -1.4, 1.98, 1.9, 1.3, 2 if quiet else 0)
        r.board("w", 0.5, ("b_listen", "b_quilt", "b_cards") if quiet else ("b_birth", "b_soup", "b_year"))
        r.fix(pb.clock, "n", 3.1, 2.3, hour=3 if quiet else 10)
        for x in (-2.7, 0, 2.7):
            r.fix(pb.wall_strip, "s", x, 2.25, 0.7)
        for x in (-3.65, 1.62):
            pb.stool_table(m, r.o + [x + 0.02, 0, 3.55], 0, 0.24, 0.52)
            pb.jug(m, r.o + [x + 0.06, 0.52, 3.6], 30, "#C9C2B4")
        p.put("bw_rug", r.o + [0, 0, -1.3], 0)
        plant(3.4, -3.4, 3 if quiet else 1)
    elif t == "COME IN":
        r.boards("wens", SAGE)
        r.board("w", -0.7, ("b_birth", "b_lamp", "b_soup", "b_school", "b_listen", "b_wed", "b_find", "b_cards"), 1.86)
        r.put("bw_hooks_2", "e", 0.5, 0.04)
        r.quilt("e", 2.75, 1.98, 1.5, 1.3, 1)
        r.fix(pb.clock, "n", -3.1, 2.3, hour=9, minute=40)
        p.put("bw_rug", r.o + [0, 0, -1.6], 0)
        plant(-3.4, -3.4, 2)
        plant(3.45, 3.4, 4)
    elif t == "SURGERY":
        r.boards("wens", "#8FA6A0")
        r.put("bw_sink", "w", 1.7)
        r.fix(pb.clock, "n", 3.1, 2.3, hour=7, minute=25)
        r.sheet("w", -0.4, "vantry", "v_clinic")
        r.fix(pb.wall_strip, "w", 1.7, 2.3, 1.4)
        r.put("bw_shelves_low", "e", -2.0)
        r.fix(pb.folded, "e", -2.0, 1.4, 0.4, 0.3, 4, ("#DCE4DE", "#8FB0A4", "#DCE4DE", "#8FB0A4"), off=0.25)
    elif t == "MEDICINES":
        r.boards("wens", SAGE)
        r.put("bw_bench_2", "e", -1.3, 0.24)
        r.board("e", -1.3, ("b_listen", "b_lamp", "b_find"))
        r.put("bw_dresser", "e", 1.6)
        r.fix(pb.clock, "n", 3.1, 2.3, hour=11)
        r.quilt("w", -2.6, 1.98, 1.5, 1.3, 3)
        p.put("bw_rug", r.o + [0, 0, -1.8], 0)
        plant(-3.4, -3.4, 5)
    elif small:
        r.boards("wen", OCHRE if t == "GUESTS" else ROSE, 1.9, 0.98)
        r.quilt("w", 0.95, 1.9, 1.4, 1.2, 1 if t == "GUESTS" else 3)
        r.put("bw_hooks_2", "e", 0.6, 0.04)
        r.fix(pb.clock, "n", 2.45, 2.1, hour=6)
        r.sheet("n", -2.5, "burrow", "b_map" if t == "GUESTS" else "b_cards")
    else:
        r.boards("wen", OCHRE)
        r.put("bw_hooks_2", "w", 0.2, 0.04)
        r.quilt("e", 0.3, 1.98, 2.2, 1.3, 2)
        r.put("bw_shelves_home", "e", -2.3)
        r.board("w", -2.5, ("b_soup", "b_wed", "b_year", "b_cards", "b_miner", "b_ore"), 1.8)
        r.fix(pb.clock, "n", 3.1, 2.3, hour=4)
        plant(-3.4, 2.3, 6)


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_ledges", [STATION, BURROW, B.GOODS])

    def f(q):
        d = ell(q, (3, -6, 30), (52, 29, 36)) + rough(q, 10, 19, 65) + rough(q, 2.5, 4.5, 66)
        d = np.minimum(d, ell(q, (-26, -4, 26), (18, 24, 24)) + rough(q, 6, 9, 67))
        for y, z, xs in ((0, 0, LOW), (4, 4, MID), (8, 8, TOP)):
            d = np.maximum(d, -slab(q, (-90, y - 0.9, -20), (90, 60, z + 0.5)))
            for x in xs:  # passages and rooms
                d = np.maximum(d, -slab(q, (x - 2.6, y - 0.9, z - 2), (x + 2.6, y + 3.6, z + 6)))
                d = np.maximum(d, -slab(q, (x - 4.9, y - 1.6, z + 4), (x + 4.9, y + 5.6, z + 13.4)))
        return np.maximum(d, -4 - q[..., 1])
    rock = Rock(f, (-58, -5, -2), (62, 28, 72))
    p.own_mesh("cliff", rock.mesh(1.4, SAND, "hill_rock", clear=[barrel(x, z + 2, y=y, half=2.6) for y, z, xs in ((0, 0, LOW), (4, 4, MID), (8, 8, TOP)) for x in xs]), solid=False)
    rooms = [((-29, -1, -4), (30, 14, 20))]
    rock.solids(p, 4, rooms)
    rock.skin(p, 4.0, lambda q: (q[:, 1] > -1.5) & (np.abs(q[:, 0]) > 27.5) & (q[:, 2] < 30), rooms)
    p.spawn("yard", (0, 0, -6), 180)
    pad(p, 0, -34)
    yard(p, -48, 48, -58, 0.7)
    ground(p, -60, 64, -58, 74, SAND)
    m = Mesh()
    pale = np.array([0.93, 0.84, 0.72])
    W = 54
    for y, z, xs in ((0, 0, LOW), (4, 4, MID), (8, 8, TOP)):
        wall(m, W, 4.0 if y < 8 else 5.0, [(-x, 0) for x in xs], ry(180), (0, y, z), "white", pale * 0.95)
        for s in (-1, 1):  # quoins that close the wall against the cliff, and a coping along the top one
            m.box("white", (0.5, 4.0 if y < 8 else 5.2, 2.4), (s * W / 2, y + (2.0 if y < 8 else 2.6), z + 1.05), bevel=0.03, color=pale * 0.85, solid=True)
        if y == 8:
            m.box("timber_dark", (W + 0.4, 0.14, 1.5), (0, 13.05, z + 0.6), bevel=0.02)
        if y:  # gallery floor with timber edge
            m.box("concrete", (W - 0.05, 0.3, 4.36), (0, y - 0.15, z - 1.8), bevel=0.02, color=pale * 0.8, solid=True)
            m.box("timber_dark", (W + 0.3, 0.34, 0.16), (0, y - 0.16, z - 4.05), bevel=0.02)
        for i, x in enumerate(xs):  # round windows between the doors
            for s in (-1, 1):
                c = (x + s * 3.6, y + 1.9, z)
                pb.porthole(m, c, 180, 0.62, "orange_panel" if (i + y) % 2 else "white_panel", i + s)
    # canopy of slats over the top gallery
    for x in (-25, -21, -15, -11, -7, -3, 3, 7, 11, 15, 21, 25):  # no post in front of a door
        m.beam("timber", (x, 12.4, 8.1), (x, 11.5, 3.9), 0.14)
        m.beam("timber_dark", (x, 8.0, 4.15), (x, 11.6, 4.15), 0.16)
        m.collide((0.2, 3.6, 0.2), (x, 9.8, 4.15))
    for i in range(10):
        m.box("timber_pale", (W, 0.03, 0.2), (0, 11.6 + 0.09 * i, 4.0 + 0.42 * i), rx(-12), bevel=0)
    # sign and the clinic's mark
    m.text("green", "THE LEDGES", 0.85, (9, 1.45, -0.01), ry(180), 0.03, B.SERIF, track=0.06)
    for x in (-24.6, 24.0):
        m.cyl("white", 0.95, 0.06, (x, 6.2, 3.99), rx(-90), seg=32)
        m.box("green", (1.2, 0.36, 0.03), (x, 6.2, 3.91), bevel=0)
        m.box("green", (0.36, 1.2, 0.03), (x, 6.2, 3.913), bevel=0)
    # landings
    m.box("concrete", (2.6, 0.3, 1.9), (-5.7, 3.844, -0.95), bevel=0.02, color=pale * 0.8, solid=True)
    m.box("concrete", (2.6, 0.3, 2.0), (3.9, 7.844, 3.1), bevel=0.02, color=pale * 0.8, solid=True)
    for c in ((-4.55, -1.75), (-6.85, -1.75)):
        m.box("timber_dark", (0.18, 3.7, 0.18), (c[0], 1.85, c[1]), solid=True)
    # quilts airing on the rails, and pots along the galleries
    for i, (x, y, z) in enumerate(((-14, 4, 0.0), (13, 4, 0.0), (-9, 8, 4.0), (22, 8, 4.0))):
        B.quilt(m, 1.9, 1.3, (x, y + 0.42, z - 0.16), rx(-90), B.QUILTS[i % len(B.QUILTS)], seed=i)
    for i, (x, y, z) in enumerate(((-13.6, 0, -0.9), (4.4, 0, -0.9), (13.4, 0, -0.9), (-21, 4, 3.3), (4.6, 4, 0.8), (16, 4, 3.3), (-9.5, 8, 7.3), (9.5, 8, 7.3), (24.5, 8, 7.3))):
        pb.planter(m, (x, y, z), 47 * i, 0.3, 0.42, 0.75, i, 26, ("#A65E3C", "#C9B295", "#4B6076")[i % 3])
        m.collide((0.62, 0.9, 0.62), (x, y + 0.45, z))
    p.own_mesh("front", m)
    # stairs, rails and lift
    p.put("st_stair_4", (-12.1, 0, -0.95), -90, scale=(1, 1, 1.0625)).put("st_stair_4", (-2.5, 4, 3.05), -90, scale=(1, 1, 1.0625))
    rails(p, (-27, 0.0), (-7, 0.0), 4)
    rails(p, (-7, -1.75), (-4.5, -1.75), 4)
    rails(p, (-4.5, -1.75), (-4.5, 0), 4)
    rails(p, (-4.5, 0.0), (19.5, 0.0), 4)
    rails(p, (23.0, 0.0), (27, 0.0), 4)
    rails(p, (-27, 4.0), (2.75, 4.0), 8)
    rails(p, (2.75, 2.0), (5.25, 2.0), 8)
    rails(p, (5.25, 2.0), (5.25, 4.0), 8)
    rails(p, (5.25, 4.0), (27, 4.0), 8)
    for y, z in ((4, 0), (8, 4)):
        for x in (-26.75, 26.75):
            rails(p, (x, z), (x, z + 4), y)
    for x, y, z in ((-9.65, 0, -0.95), (-0.05, 4, 3.05)):  # sides of the stairs
        for s in (-1, 1):
            p.collide((6.7, 1.3, 0.3), (x + 0.1, y + 2.95, z + 0.85 * s), rz(math.degrees(math.atan2(4.0, 5.1))))
    q = Mesh()
    q.box("steel_dark", (3.0, 0.1, 3.0), (0, -0.04, 0), bevel=0.01, solid=True)
    q.box("grating", (2.8, 0.01, 2.8), (0, 0.016, 0), bevel=0)
    for x in (-1.45, 1.45):
        q.box("steel_dark", (0.03, 0.12, 2.86), (x, 0.08, 0), bevel=0.004)
        for y in (0.55, 1.05):
            q.rod("yellow", (x, y, -1.42), (x, y, 1.42), 0.02, seg=16, caps=True)
        for z in (-1.42, -0.47, 0.47, 1.42):
            q.rod("yellow", (x, 0.0, z), (x, 1.05, z), 0.02, seg=16, caps=True)
            q.box("steel_dark", (0.09, 0.012, 0.09), (x, 0.017, z), bevel=0.002)
        q.collide((0.08, 1.0, 2.9), (x, 0.5, 0))
        q.box("steel_dark", (0.16, 0.3, 0.34), (x * 1.09, 0.16, 1.3), bevel=0.02)  # motor that climbs the rack on the post
    q.box("steel_dark", (0.12, 0.26, 0.09), (1.41, 0.92, 0.47), bevel=0.01)
    for y, c in ((0.98, "#4F7566"), (0.87, "#9A3B2C")):
        q.cyl("plastic", 0.022, 0.016, (1.35, y, 0.47), rz(90), seg=20, color=c)
    p.moving("lift_stretcher", "lift", q, (21.25, 0.02, -1.65), (0, 3.98, 0), 6.0, radius=2.6, use_at=(19.0, 0, -2.4))
    s = Mesh()
    rails(p, (19.5, -3.25), (23, -3.25), 4)
    for x in (19.5, 23.0):
        rails(p, (x, -3.25), (x, 0), 4)
    for x in (19.55, 22.95):
        s.box("orange_panel", (0.24, 7.2, 0.3), (x, 3.6, -0.3), bevel=0.03, solid=True)
        s.box("steel_dark", (0.4, 0.03, 0.5), (x, 0.015, -0.3), bevel=0.005)
        k = -1 if x > 21 else 1
        s.box("steel_satin", (0.03, 7.0, 0.05), (x + k * 0.13, 3.6, -0.3), bevel=0)
        for i in range(116):
            s.box("steel_satin", (0.025, 0.03, 0.05), (x + k * 0.152, 0.15 + 0.06 * i, -0.3), bevel=0)
    s.box("orange_panel", (3.64, 0.4, 0.4), (21.25, 7.2, -0.3), bevel=0.04)
    s.box("steel_dark", (0.9, 0.7, 0.7), (21.25, 7.7, -0.3), bevel=0.05)
    for i in range(12):  # stripes where the upper gallery is open to the lift
        s.box("yellow" if i % 2 else "black", (0.29, 0.006, 0.22), (19.66 + 0.29 * i, 4.004, 0.12), bevel=0, skip="-y")
    p.own_mesh("lift_frame", s)
    # rooms: a short passage, then a room cut into the rock
    names = {(0, -18): "WARD", (0, 0): "COME IN", (0, 18): "SURGERY", (4, -9): "MEDICINES", (4, 9): "QUIET WARD", (8, -18): "STAFF", (8, 0): "TEA ROOM", (8, 18): "GUESTS"}
    k, inside = 0, Mesh()
    for y, z, xs in ((0, 0, LOW), (4, 4, MID), (8, 8, TOP)):
        for x in xs:
            k += 1
            t = names[(y, x)]
            p.put("bw_tunnel_4" + "abc"[k % 3], (x, y, z + 2.4))
            doorway(p, f"door_{k}", (x, y, z + 1.0), 0, ("sign_green", "white_panel", "orange_panel", "blue_grey")[k % 4], t)
            if t in ("STAFF", "GUESTS"):
                family_room(p, (x, y, z + 7.4), 180, k, (f"bed_{k}a", f"bed_{k}b"))
                furnish(p, inside, (x, y, z + 7.4), t)
                continue
            o = np.array([x, y, z + 8.4])
            p.put("bw_room_8", o, 180)
            furnish(p, inside, o, t)
            p.light(o + [0, 3.0, 0], "#FFE9CF" if y == 0 else WARM_LIGHT, 3.6, 9, shadow=t in ("COME IN", "WARD"), far=45)
            p.probe(o + [0, 2.2, 0], (8.4, 5, 8.4), "#B8A890", 0.5)
            put = lambda n, dx, dz, a=0, dy=0.0, **kw: p.put(n, o + [dx, dy, dz], a, **kw)
            if "WARD" in t:
                for i, dx in enumerate((-2.7, 0, 2.7)):
                    put("bw_sickbed", dx, 3.9, 180)
                    p.point(f"bed_{k}{'abc'[i]}", "bed", o + [dx, 0, 1.2], 1.3, label="Rest")
                put("bw_curtain", -1.35, 2.6, 90)
                put("bw_curtain", 1.35, 2.6, 90)
                put("bw_dresser", -3.9, -1.6, 90)
                put("bw_chair", 3.2, -1.2, -120)
            elif t == "COME IN":
                put("bw_counter_2", 0, 1.4, 180)
                put("bw_shelves_clinic", 0, 3.95, 180)
                put("bw_shelves_home", -2.65, 3.95, 180)
                for dz in (-1.8, 0.4):
                    put("bw_bench_2", -3.6, dz, 90)
                put("bw_terminal_clinic", 3.3, -2.6, -45)
            elif t == "SURGERY":
                put("bw_theatre", 0, 0.6, 0)
                put("bw_shelves_clinic", 0, 3.95, 180)
                put("pr_locker", 3.75, 0.4, -90)
                put("pr_locker", 3.75, 1.64, -90)
                put("bw_curtain", -2.2, -1.2, 40)
                p.light(o + [0, 2.1, 0.7], "#F4F6FF", 5, 4, spot=50, aim=(0, -1, 0), far=40)
            elif t == "MEDICINES":
                for dx in (-2.55, 0, 2.55):
                    put("bw_shelves_clinic", dx, 3.95, 180)
                put("bw_shelves_low_b", -3.95, 0, 90)
                put("bw_counter_2", 0, 0.6, 180)
            else:
                put("bw_range_3", 0, 3.97, 180)
                put("bw_sink", -2.75, 3.95, 180)
                put("bw_shelves", 2.75, 3.95, 180)
                put("bw_table_4", 0, 0, 0)
                put("bw_bench_4", 0, -0.95)
                put("bw_bench_4", 0, 0.95)
            if t != "SURGERY":
                room_lamp(p, "bw_room_8", o, 180, 0, 0.4)
            if t == "SURGERY":
                p.point("term_surgery", "terminal", o + [0, 0, -1.2], 1.4, label="Surgery")
    pb.grain(inside)
    p.own_mesh("inside", inside, far=45)
    for y, z in ((0, -1.6), (4, 2.2), (8, 6.2)):
        for x in ((-22, -15.7, 5, 21) if y == 0 else (-22, -9, 5, 21)):
            p.put("bw_wall_lamp", (x, y + 3.3, z + {0: 1.6, 4: 1.8, 8: 1.8}[y]), 180)
            p.light((x, y + 3.0, z), WARM_LIGHT, 2.6, 10, far=200) if x in (-15.7, -9, 21) else None
    p.put("bw_fuel_post", (14, 0, -16), -90).put("pr_workbench_c", (-22.5, 0, -1.1), 180).put("bw_net_stack", (-14, 0, -16), 90).put("ex_bw_mast", (32, -0.5, -4))
    p.point("term_fuel", "terminal", (13, 0, -16), 1.6, label="Fuel").point("term_repair", "terminal", (-22.5, 0, -2.1), 1.6, label="Repair")
    p.point("term_clinic", "terminal", (0, 0, 8.6), 1.6, label="Clinic").point("term_medicines", "terminal", (-9, 4, 11.8), 1.6, label="Medicines").point("term_jobs", "terminal", (2.7, 0, 6.4), 1.4, label="Jobs")
    p.volume("interior_low", "interior", (0, 2.4, 6.6), (46, 5, 12)).volume("interior_mid", "interior", (0, 6.4, 10.6), (28, 4.8, 12)).volume("interior_top", "interior", (0, 10.4, 14.4), (46, 5, 12))
    p.view("outside", (-44, 17, -52), (2, 4, 4), 54).view("face", (-8, 1.75, -15), (3, 5.4, 4), 80).view("gallery", (-25, 9.75, 5.6), (10, 8.6, 5.2), 75)
    p.view("ward", (-21.2, 1.7, 5.2), (-17, 1.0, 11), 85).view("surgery", (21, 1.75, 5.2), (17.4, 1.1, 10.4), 82)
    return p
