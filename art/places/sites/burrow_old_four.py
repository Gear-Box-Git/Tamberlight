"""Old Four: a collapsed shaft, now a smugglers' camp. Not switched on.

Burrow gave this shaft up after a cave-in. Its collar is broken, half its mouth is blocked, and nets hide the rest.
Behind the rubble the old airlock still works. A vault in the last dry room holds what never went on a manifest.
Origin on the deck at the foot of the back wall. The mouth is at -Z.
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
from .burrow_ledges import Walls

AX, R = 9.0, 16.2        # height of the shaft's axis and its radius: the big shaft at 0.6 size


def dwell(p):
    """What the people who hide here have brought in with them: a place to sleep, a place to wait, and goods in every corner."""
    m = Mesh()
    bunk, hub = Walls(p, m, (-17, 0, 12), 3.0), Walls(p, m, (-8, 0, 12), 4.0)
    p.put("bw_rug", bunk.o + [0.1, 0, -0.2], 90, scale=0.9)
    bunk.quilt("w", -0.5, 1.75, 1.9, 1.3, 1)
    bunk.put("bw_hooks_2", "s", 1.5, 0.04)
    bunk.sheet("s", -0.2, "burrow", "b_map")
    bunk.sheet("n", 2.45, "burrow", "b_cards")
    pb.radio(m, bunk.o + [-2.12, 0.76, 2.5], 200)
    pb.lantern(m, bunk.o + [-0.5, 0.76, 2.5], 20)
    pb.stool_table(m, bunk.o + [-2.5, 0, -0.9], 0, 0.24, 0.5)
    pb.lantern(m, bunk.o + [-2.5, 0.5, -0.9], 70, "#4B6076")
    p.collide((0.5, 0.5, 0.5), bunk.o + [-2.5, 0.25, -0.9])
    p.light(bunk.o + [-2.3, 1.0, -0.9], "#FFB468", 1.2, 4, far=40)
    # where the ways meet: sacks, drink and other people's crates, each marked for somebody
    for k, (x, z, yaw, label) in enumerate(((-3.55, -3.45, 90, "FLOUR"), (-3.5, -2.95, 75, "SUGAR"), (-3.0, -3.55, 10, "TEA"), (-3.35, -3.2, 40, "SALT"))):
        pb.sack(m, hub.o + [x, 0.44 if k == 3 else 0, z], yaw, 0.44, 0.52, 0.3, label=label, seed=k)
    p.collide((1.2, 0.9, 1.2), hub.o + [-3.35, 0.45, -3.3])
    for n_, x, z, a, s in (("pr_crate_orange", -3.25, 3.2, 4, 0.8), ("pr_crate_white", -3.3, 3.15, -14, 0.6), ("pr_drum", 3.5, 3.5, 20, 1), ("pr_drum", 2.85, 3.55, 70, 1), ("bw_bench_2", 3.5, -3.15, -90, 1)):
        p.put(n_, hub.o + [x, 1.0 if s == 0.6 else 0, z], a, scale=s)
    hub.board("s", 3.1, ("b_listen", "b_ore", "b_find"))
    hub.sheet("w", 3.1, "burrow", "b_miner", 2.1)
    hub.fix(pb.clock, "n", 3.05, 2.2, hour=2, minute=35)
    pb.hard_hat(m, hub.o + [3.5, 1.16, 3.5], 40)
    for i in range(5):
        pb.bottle(m, hub.o + [2.7 + 0.13 * i, 0.89, 3.5 + 0.06 * (i % 2)], 50 * i, ("#3B4A2A", "#5A3A1E")[i % 2], label="GIN")
    m.merge(B.sign("NO WAY THROUGH", size=0.17, mat="yellow"), (-8, 3.5, 15.75), ry(180))
    p.own_mesh("dwell", m)


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_old_four", [STATION, BURROW, B.GOODS])
    far = -44.0

    def f(q):
        d = ell(q, (-6, 2, -2), (52, 40, 50)) + rough(q, 18, 26, 35) + 14 * np.abs(B.fbm(q / 13, 3, 36) - 0.5) - 1
        r = np.hypot(q[..., 0], q[..., 1] - AX)
        d = np.maximum(d, -np.maximum(r - R - 0.9, q[..., 2] - 4.6))
        return np.maximum(d, -np.maximum(r - R - 5 - 0.8 * (far + 6 - q[..., 2]), q[..., 2] - far - 6))
    rock = Rock(f, (-72, -48, -64), (60, 56, 62))
    p.own_mesh("rock", rock.mesh(1.7, B.GREY * 0.8, clear=[barrel(-8, 6)]), solid=False)
    rock.solids(p, 5, [((-17, -8, -60), (17, 26, 4)), ((-12, -1, -2), (22, 6, 32))])
    rock.skin(p, 5.5, lambda q: (np.hypot(q[:, 0], q[:, 1] - AX) > R + 1.6) & (q[:, 1] > -22), sink=0.3)
    p.spawn("camp", (3, 0, -7), 0)
    for i in range(6):
        p.put("bw_shaft_8a" if i % 2 else "bw_shaft_8b", (0, AX, far + 4 + 8 * i), scale=(0.6, 0.6, 1), solid=False, rot=rz(47 * i), tint=0.75)
    for i in range(24):
        q = rz(15 * (i + 0.5))
        p.collide((0.6, 4.5, 48), q @ np.array([R + 0.45, 0, 0]) + [0, AX, far + 24], q)
    p.collide((2 * R, R - AX, 0.6), (0, (AX - R) / 2, 4.5))  # the rock face under the deck
    for s in (-1, 1):  # where the shaft curves in over the edges of the deck
        p.collide((1.0, 1.2, 10), (14.25 * s, 0.6, -1))
    pad(p, 0, -24, nx=3, nz=9)
    for j in range(3):
        for i in range(4):
            p.put("bw_deck", (8 * (i - 1.5), 0, (-4, 0, 3.02)[j]), scale=(1, 1, (1, 1, 0.51)[j]))
    for x in (-12, 12):
        rails(p, (x, -41.75), (x, -24))
    rails(p, (-12, -41.75), (12, -41.75))
    for s in (-1, 1):
        rails(p, (12 * s, -24), (12 * s, -6))
        rails(p, (12 * s, -5.75), (15.5 * s, -5.75))
    g = np.random.default_rng(44)
    m = Mesh()
    for i in range(26):  # what is left of the collar
        a = 360 * (i + 0.5) / 26
        if 20 < a < 78 or 118 < a < 132 or i in (15,):
            continue
        q = rz(a + 3 * g.normal()) @ rx(4 * g.normal())
        at = rz(a) @ np.array([R + 1.0 + 0.25 * g.normal(), 0, 0]) + [0, AX, far - 0.6 + 0.6 * g.normal()]
        m.box(B.SEGMENTS[g.integers(8)], (2.2, 4.0, 5.0), at, q, bevel=0.12, color=0.5 + 0.35 * g.random(), solid=True)
        m.box("rust", (2.3, 0.4, 5.1), at + rz(a) @ np.array([0, 2.0, 0]), q, bevel=0)
    for at, s in (((16, 27, -58), (2.2, 4, 5)), ((6, 34, -66), (2, 3.6, 4.6)), ((24, 21, -70), (1.6, 3, 4))):  # and what floated off
        q = rz(g.uniform(0, 90)) @ rx(g.uniform(0, 90))
        m.box(B.SEGMENTS[g.integers(8)], s, at, q, bevel=0.12, color=0.6, solid=True)
    # scrim nets over the open side: rags on wires
    for i in range(9):
        a, b = math.radians(18 + 8 * i), math.radians(172 - 7 * i)
        A, C = np.array([R * math.cos(a), AX + R * math.sin(a), far + 0.5]), np.array([R * math.cos(b), AX + R * math.sin(b), far + 0.5])
        if A[1] < 14:
            continue
        c = catenary(A, C, 0.6, 26)
        m.tube("rubber", c, 0.03, 4)
        for u, v in zip(c[:-1], c[1:]):
            if g.random() < 0.72:
                h = 1.2 + 1.0 * g.random()
                pts = np.array([[u, (u + v) / 2 + [0, 0, 0.12], v], [u - [0, h, 0.1], (u + v) / 2 - [0, h * 1.1, -0.2], v - [0, h * 0.9, 0]]])
                B.skin(m, "cloth", pts, (0, 10, -200), B.GREY * (0.3 + 0.25 * g.random()))
    p.own_mesh("mouth", m)
    # the fall: one heap of boulders against the back wall, leaving a way through at -X
    lumps = [(np.array([g.uniform(-3.5, 14), 0, g.uniform(-2.6, 3)]), g.uniform(1.6, 3.6)) for _ in range(20)]
    lumps += [(np.array([g.uniform(6, 13), g.uniform(2, 5), g.uniform(-1, 3)]), g.uniform(2, 4)) for _ in range(8)]
    lumps += [(np.array([-12.8, 0.5, 1.0]), 2.2), (np.array([-13.8, 2.6, 2.0]), 2.4)]

    def heap(q):
        d = np.full(q.shape[:-1], 1e3)
        for i, (c, s) in enumerate(lumps):
            v = q - c
            n = v @ np.linalg.qr(np.random.default_rng(i).normal(size=(3, 3)))[0]
            d = np.minimum(d, 0.55 * np.abs(n).max(-1) + 0.45 * np.linalg.norm(n, axis=-1) - s * 0.86)
        return d + rough(q, 0.8, 1.2, 38) + 0.55 * np.abs(B.fbm(q / 0.8, 3, 39) - 0.5)
    h = Rock(heap, (-19, -1.2, -10), (18, 11, 6))
    p.own_mesh("rubble", h.mesh(0.42, B.GREY * 0.95, flat=True), solid=False)
    n = Rock(heap, (-19, -1, -10), (18, 11, 6))
    n.f = lambda q: heap(q) - 0.5
    n.solids(p, 1.0)
    m = Mesh()
    wall(m, 34, 27, [(8, 0)], ry(180), (0, 0, 4), rings=False)
    q = Mesh()
    B.hoop(q, B.ARCH, 0.5, 0.34, 0.06, seed=6)
    m.merge(q, (-8, 0, 3.8))
    m.text("paint_white", "SHAFT FOUR", 0.9, (-6.5, 8.6, 3.59), ry(180) @ rz(-7), 0.01, B.SERIF, color=0.6)
    m.text("red", "CLOSED", 0.6, (-8.0, 4.0, 3.59), ry(180) @ rz(4), 0.01, B.SERIF)
    # tents: canvas over ropes
    for x, z, yaw in ((7.6, -9.5, 80), (-8.4, -10.5, -100), (8.4, -14.5, 96)):
        i = int(x > 0) + int(x > 8)
        pb.tarp_tent(m, (x, 0, z), yaw, ("#5B5F58", "#6A6352", "#6E5A48")[i], (("#4F7566", "#C9C0AF", "#8A6A4C", "#2F5A5C"), ("#8A3A2C", "#C9B295", "#4B6076", "#B5602F"), ("#4B6076", "#C9C0AF", "#6E3B2C", "#B58A5C"))[i], i + 1)
    pb.fire_drum(m, (0.8, 0, -9.2))
    k = np.random.default_rng(12)
    for i in range(46):  # broken stone at the foot of the fall
        x = k.uniform(-4.5, 11.8)
        z = -3.2 - 1.6 * k.random() ** 2
        d = 0.12 + 0.42 * k.random(3) ** 1.6
        pb.stone(m, (x, d[1] * 0.36, z), 360 * k.random(), d, i, B.GREY * (0.8 + 0.4 * k.random()))
        if d.max() > 0.6:
            m.collide(tuple(d * 0.8), (x, d[1] * 0.36, z))
    # what they burn, and where they cook it
    for i in range(9):
        m.rod("timber_dark", (-0.55 + 0.05 * (i % 2), 0.05 + 0.09 * (i // 3), -9.9 + 0.11 * (i % 3)), (0.15 + 0.05 * (i % 2), 0.05 + 0.09 * (i // 3), -9.95 + 0.11 * (i % 3)), 0.045, seg=12, caps=True, color=0.6 + 0.1 * (i % 4))
    p.own_mesh("camp", m)
    for x, z, a in ((-0.8, -8.2, 130), (2.3, -8.3, -130), (0.9, -10.9, 0)):
        p.put("bw_chair", (x, 0, z), a + 180)
    for n_, x, z, a in (("bw_net_stack", -9.6, -15.5, 82), ("pr_crate_teal", 4.9, -12.6, 20), ("pr_crate_white", 3.2, -13.9, -8), ("pr_drum", 9.6, -6.6, 0), ("pr_drum", 10.2, -7.3, 0),
                        ("pr_workbench_c", -6.4, -6.9, 160), ("bw_fuel_post", 10.6, -20, -90), ("bw_terminal", 5.2, -5.6, 165)):
        p.put(n_, (x, 0, z), a, tint=0.7)
    # behind the rubble
    underfloor(p, -21, 5, 4.5, 19)
    lock(p, "lock", (-8, 0, 6))
    p.put("bw_node_rock_4", (-8, 0, 12))
    p.put("bw_tunnel_2", (-3, 0, 12), 90).put("bw_tunnel_2", (-13, 0, 12), 90).put("bw_tunnel_2", (-8, 0, 17))
    p.put("bw_room_rock_6", (1, 0, 12), -90).put("bw_room_rock_6", (-17, 0, 12), 90).put("bw_rocks", (-6.6, 0, 9.2), 200)
    f = Mesh()  # the old way on, choked with fallen rock
    k = np.random.default_rng(7)
    f.box(B.STONE, (4.4, 3.8, 0.4), (-8, 1.6, 18.15), bevel=0, color=B.WARM * 0.35)
    for i in range(70):
        t = k.random()
        d = 0.35 + 0.75 * k.random(3) * (1.15 - 0.4 * t)
        pb.stone(f, (-8 + k.uniform(-1.6, 1.6), 0.15 + 2.7 * t, 16.75 + 0.95 * t + k.uniform(-0.15, 0.35)), 360 * k.random(), d, i, B.GREY * (0.75 + 0.4 * k.random()))
    f.collide((3.8, 1.4, 2.0), (-8, 0.7, 17.4)).collide((3.8, 3.2, 1.2), (-8, 1.6, 17.8))
    p.own_mesh("choke", f)
    room_lamp(p, "bw_node_rock_4", (-8, 0, 12))
    room_lamp(p, "bw_room_rock_6", (1, 0, 12), -90)
    room_lamp(p, "bw_room_rock_6", (-17, 0, 12), 90)
    p.put("bw_bulk_lamp", (-8.0, 3.62, 3.6), 180, tint=(1.0, 0.45, 0.35)).put("bw_lamp_post", (12.35, 0, -17), -90, tint=0.75)
    doorway(p, "door_vault", (-3, 0, 12), 90, "rust")
    for n_, x, z, a in (("pr_crate_orange", 2.9, 10.2, 5), ("pr_crate_green", 2.9, 11.6, -4), ("pr_crate_white", 2.9, 13.0, 2), ("pr_crate_teal", 1.4, 14.0, 9)):
        p.put(n_, (x, 0, z), a)
    p.put("pr_crate_white", (2.9, 1.25, 10.9), 12, scale=0.8).put("bw_shelves_b", (0.4, 0, 9.05), 0).put("bw_bunk_c", (-17, 0, 9.05), 0).put("bw_table_2", (-18.3, 0, 14.3), 0).put("bw_chair", (-18.1, 0, 13.4), 0)
    dwell(p)
    p.light((0.8, 1.6, -9.2), "#FF9A4A", 16, 18, shadow=True, far=120)
    p.light((11.0, 5.4, -17), "#FFB468", 7, 18, far=200).light((-8, 3.2, 1.4), "#FF5A3A", 5, 9, far=120)
    w = Mesh()
    for a, b in (((-16.6, 8.0, -4), (16.6, 7.4, -12)), ((-16.6, 7.0, -16), (16.6, 7.4, -12))):  # stolen lamps on one long wire
        c = catenary(a, b, 1.6, 14)
        w.tube("rubber", c, 0.015, 8)
        for j in range(2, 14, 2):
            p.put("bw_lamp", c[j])
        p.light(c[7] - [0, 0.5, 0], "#FFC27A", 7, 15, far=150)
    p.own_mesh("wire", w)
    p.light((-8, 2.6, 12), "#FFB468", 1.8, 8, far=40).light((1, 2.4, 12), "#FFE3C0", 1.6, 6, far=40).light((-18.2, 1.5, 13.6), "#FFB468", 2.2, 6, far=40)
    p.point("term_fuel", "terminal", (9.6, 0, -20), 1.6, label="Fuel").point("term_repair", "terminal", (-6.0, 0, -8.0), 1.6, label="Repair")
    p.point("term_fence", "terminal", (5.0, 0, -6.6), 1.5, label="No questions").point("term_vault", "terminal", (0.6, 0, 12), 1.6, label="Vault").point("bed_1", "bed", (-17, 0, 10.5), 1.3, label="Rest")
    p.volume("gravity_deck", "gravity", (0, 5, -19.5), (32, 11, 47), (0, -9.81, 0)).volume("gravity_in", "gravity", (-8, 2.5, 11.5), (26, 6, 15), (0, -9.81, 0))
    p.volume("interior_home", "interior", (-8, 2.5, 13.2), (26, 6, 11.4))
    p.view("outside", (-58, 40, -112), (0, 6, -20), 56).view("camp", (-3, 1.7, -19), (0.6, 2.6, 0), 80).view("mouth", (3, 1.8, -2), (0, 9, -44), 80)
    p.view("vault", (-1.4, 1.7, 13.4), (2.6, 0.9, 10.8), 85)
    return p
