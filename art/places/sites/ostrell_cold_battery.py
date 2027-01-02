"""Cold Battery: a dead gun battery above the crevasses of Sill, now run by smugglers. Type: smuggler camp.

Put it on Sill at lat 15.870, lon 67.826, y = 0 set 1.2 m above the ground there, with -Z facing the drop. Three gun rooms stand in a stagger.
The front door is on the first room. The last room is broken open to the ice, and that is the back way out.
Behind a sliding shelf in the middle room is the stash.
"""
import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, catenary, rx, ry, rz
from ..kit.place import Place
from ..kit.waymarks import waymarks
from ..kits.ostrell import H, KIT as OSTRELL, KNEE, LEAN, SLOPE, TALL, armour, bx, plate
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..ostrell.common import DOOR_HOLE, chunk, deck, door, ground, inside, outer_door, pad, ramp, room, shell, slab

WORN = dict(miss=0.13, tone=(0.35, 0.85), course=1.4)


def tarp(m, a, b, drop, color, seg=10):
    """Sagging sheet between two level lines, from a (x, y, z) to b, hanging `drop` in the middle."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    m.sheet("cloth", lambda u, v: (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * v - drop * 4 * u * (1 - u) * (0.6 + 0.4 * v),
                                   a[2] + (b[2] - a[2]) * v), seg, 6, color=color)


def bulb(m, q, r):
    """Lamp hanging from a cable at `q`: a rubber holder and a clear bulb with a collar."""
    m.cyl("rubber", r * 0.45, r * 1.1, q - [0, r * 1.1, 0], seg=12, bevel=r * 0.1)
    m.lathe("lamp_warm", [(0, -3.0 * r), (0.5 * r, -2.85 * r), (0.85 * r, -2.4 * r), (0.9 * r, -2.0 * r), (0.6 * r, -1.4 * r), (0.4 * r, -1.05 * r)], q, seg=16, crease=80, color=0.7)


def build():
    p = Place("ostrell_cold_battery", [OSTRELL, STATION])
    g = np.random.default_rng(505)
    m = Mesh()
    p.spawn("pad", (-16, 0, -12), 180)
    slab(m, -23, 25, -10.5, 15.4, depth=4.2, mat="apron_dry", color=0.75)
    ramp(m, 25, 2, -90, 4.0, color=0.6)
    slab(m, -34.5, 10.5, -56, -10.5, depth=4.2, mat="steel_dark", color=0.8)
    drift.round_yards(m, [(-34.5, 10.5, -56, -10.5), (-23, 25, -10.5, 15.4)], 5, lap=1.6, **drift.lie(p, drift.ICE))
    deck(m, -34.5, 10.5, -56, -10.5, (-12, 0, -33))
    snow = drift.lie(p, drift.ICE)
    drift.tongues(m, (-34.5, 10.5, -56, -10.5), 9, 61, **snow)
    drift.tongues(m, (-23, -17, -10, -3), 1, 62, clear=[(-21.5, -7, 2.5), (-18, -2, 2.5)], **snow)
    pad(p, m, "pad_1", -12, -33, 42, 42, "?")
    # rooms: front, link, den, link, broken; and the stash
    room(p, -20, -12, 0, 8, doors=(("n", 0), ("e", 1)), special={("w", 0): "ob_wall_service"})
    room(p, -11.4, -3.4, 4, 8, doors=(("w", 0), ("e", 0)))
    room(p, -2.8, 5.2, -4, 8, doors=(("w", 2), ("e", 0), ("s", 0)), special={("n", 0): "ob_wall_rail"})
    room(p, 5.8, 13.8, -4, 0, doors=(("w", 0), ("e", 0)))
    room(p, 14.4, 22.4, -8, 0, doors=(("w", 1),), special={("n", 0): None, ("n", 1): None, ("e", 0): None})
    room(p, -2.8, 5.2, 8.6, 12.6, doors=(("n", 0),))
    door(p, "door_a", (-11.7, 0, 6), 90)
    door(p, "door_b", (-3.1, 0, 6), 90)
    door(p, "door_c", (5.5, 0, -2), 90)
    door(p, "door_d", (14.1, 0, -2), 90)
    outer_door(p, m, "door_front", "n", -18, 0)
    # one hull for each room, plates gone here and there
    shell(m, g, -20, -12, 0, 8, holes=[("n", -18, *DOOR_HOLE), ("e", 6, 2.15, 0, 3.4)], y1=5.0, base=2.0, **WORN)
    shell(m, g, -11.4, -3.4, 4, 8, sides="ns", y1=4.0, base=1.0, **WORN)
    shell(m, g, -2.8, 5.2, -4, 12.6, holes=[("w", 6, 2.15, 0, 3.4), ("e", -2, 2.15, 0, 3.4)], y1=5.4, base=2.0, **WORN)
    shell(m, g, 5.8, 13.8, -4, 0, sides="ns", y1=4.0, base=1.0, **WORN)
    shell(m, g, 14.4, 22.4, -8, 0, sides="wse", holes=[("w", -2, 2.15, 0, 3.4), ("e", -6.6, 1.6, 0, 3.2)], y1=5.0, base=2.0, **{**WORN, "miss": 0.24})
    armour(m, [(23.6, H, -8.5), (13.2, H, -8.5), (13.9, 5.0, -8.5), (22.9, 5.0, -8.5)], g, 0.9, (1, 3), (0.04, 0.2), miss=0.2, solid=0.5)
    for x, s in ((14.5, -1), (22.3, 1)):  # raw ends of the side walls
        plate(m, "belly", [(x, 0), (x + s * 1.9, 0), (x + s * 0.75, H + 0.2), (x - s * 0.8, H + 0.2)][::s], 0.4, (0, 0, -8.45))
        m.collide((1.6, H, 0.5), (x + s * 0.8, H / 2, -8.25))
    # torn edges and rubble where the last room is open
    for i in range(26):
        s = 0.25 + 0.8 * g.random(3) * (1, 0.6, 1)
        at = np.array([14.4 + 9.5 * g.random(), s[1] / 2 - 0.05, -9.8 + 1.6 * g.random()])
        if 17.0 < at[0] < 19.8:
            continue
        chunk(m, ("mid", "belly", "grey")[i % 3], s, at, ry(90 * g.random()) @ rx(25 * g.random()), i, solid=s[1] > 0.4)
    for x in (14.5, 16.2, 20.6, 22.3):
        m.beam("rust", (x, 0, -8.2), (x + 0.3 * g.random(), 2.2 + g.random(), -8.4 - 0.6 * g.random()), 0.12)
        m.collide((0.3, 2.2, 0.5), (x + 0.1, 1.1, -8.4))
    tarp(m, (14.2, 3.4, -7.8), (22.6, 2.5, -10.4), 0.5, "#8A5A34")
    for x in (14.4, 22.4):
        m.rod("steel_dark", (x, 0, -10.4), (x, 2.55, -10.4), 0.05, seg=16, caps=True)
        m.collide((0.12, 2.5, 0.12), (x, 1.25, -10.4))
        m.cyl("steel_dark", 0.12, 0.015, (x, 0, -10.4), seg=20)
    # dead guns, one split barrel each
    for x, z, yaw, tilt, k in ((-16, 4, 170, 4, 0.75), (1.2, 2, 200, -5, 0.85), (18.4, -3.6, 140, 9, 0.75)):
        p.put("ob_ex_turret", (x, 4.9 if k < 0.8 else 5.3, z), rot=rz(tilt) @ ry(yaw) @ rx(5), scale=k, tint="#B08C78", solid=False)
        m.collide((6, 3, 6), (x, 6.6, z))
    # patched net and lamps over the pad side
    for a, b in (((-12, 4.6, -1.8), (-2.8, 5.0, -6)), ((-2.8, 5.0, -6), (5.2, 4.9, -6)), ((5.2, 4.9, -6), (14.4, 4.4, -8.4))):
        c = catenary(a, b, 0.8, 10)
        m.tube("black", c, 0.015, 5)
        for q in c[1:-1:2]:
            bulb(m, q, 0.06)
        p.light(c[5] - [0, 0.3, 0], "#FFB46A", 1.6, 9, far=160)
    tarp(m, (-2.4, 4.3, -5.0), (4.8, 2.7, -9.6), 0.45, "#5B6250")
    for x in (-2.4, 4.8):
        m.rod("steel_dark", (x, 0, -9.6), (x, 2.75, -9.6), 0.05, seg=16, caps=True)
        m.collide((0.12, 2.7, 0.12), (x, 1.35, -9.6))
        m.cyl("steel_dark", 0.12, 0.015, (x, 0, -9.6), seg=20)
    q = ry(180) @ rx(-17)
    bx(m, "belly", (3.7, 0.66, 0.3), np.array([-15.0, 1.7, -1.74]) + q @ np.array([0, 0.15, -0.154]), q, bevel=0.02)
    m.text("orange", "NO QUESTIONS", 0.42, (-15.0, 1.7, -1.74), ry(180) @ rx(-17), depth=0.01, track=0.05)
    # lamps strung up inside
    for x0, z0, x1, z1 in ((-19.4, 1, -12.6, 7), (-10.8, 6, -4, 6), (-2.2, -3.2, 4.6, 7.2), (6.4, -2, 13.2, -2), (-2.2, 10.6, 4.6, 10.6)):
        c = catenary((x0, 2.95, z0), (x1, 2.95, z1), 0.25, 10)
        m.tube("black", c, 0.01, 5)
        for q in c[1:-1:2]:
            bulb(m, q, 0.04)
    # by the table in the den: what the one who sleeps there has pinned up
    pb.notice_board(b := Mesh(), (0, 0, 0), 0, ("b_map", "b_wed", "b_cards", "b_find", "b_school", "b_ore"), cols=3, w=1.1, h=0.86)
    m.merge(b, (-2.8 + (1.85 - KNEE) * LEAN / (H - KNEE) + 0.004, 1.85, -2.0), ry(90) @ rx(SLOPE))      # flat on the leaning wall, between two ribs
    p.own_mesh("battery", m)
    # front room: look-out
    p.put("ob_p_table_b", (-15.6, 0, 3.2), 20)
    p.put("ob_p_gunrack", (-15.0, 0, 7.7), 180)
    p.put("ob_p_heater", (-19.2, 0, 6.6), 130)
    p.put("ob_p_barrier", (-13.6, 0, 1.6), 30)
    # link: goods both sides, room to pass
    for x, c, a in ((-9.8, "orange", 5), (-7.4, "white", -7)):
        p.put(f"pr_crate_{c}", (x, 0, 4.8), a, 0.9, tint="#A89A88")
    # den: bar, trades, jobs without names
    p.put("ob_p_counter_fence", (2.6, 0, 3.2), -90, 0.9)
    p.point("term_shop", "terminal", (1.4, 0, 3.2), 1.5, label="Fence")
    p.put("ob_p_jobs", (3.2, 0, 8 - TALL - 0.1), 180, 0.85)
    p.point("term_jobs", "terminal", (2.9, 0, 6.5), 1.5, label="Work, no names")
    p.put("ob_p_table", (-0.6, 0, -1.8), 78)
    for x, z in ((3.4, -3.4), (4.5, -0.1)):
        p.put("pr_drum", (x, 0, z), tint="#C07A50")
    p.put("ob_p_bunk_b", (-1.7, 0, 1.7), 90)
    p.point("bed_1", "bed", (-0.4, 0, 1.7), 1.5, label="Sleep")
    shelf = Mesh().merge(OSTRELL.pieces["ob_p_shelf"], (0, 0, 0), scale=(1.0, 1.24, 0.9))
    p.moving("door_hidden", "door", shelf, (-0.8, 0, 7.05), (-1.05, 0, 0), 2.5, yaw=180, radius=1.6, use_at=(-0.8, 0, 6.2))
    # what people live with here: rugs to keep the plate floor off the feet, what they own, and a second shelf behind the bar
    k = Mesh()
    D.rug(k, -0.2, 1.7, 1.5, 4.9, "#7E3A31", "#C9B295", across=True)
    D.wall(k, -2.72, 3.45, 90, lambda w: (D.trunk(w, 0, color="#5B6250"), D.trunk(w, 0, 0.3, "#7A4A34", (0.5, 0.24, 0.34))), solid=(0.66, 0.56, 0.42))
    D.wall(k, -2.72, 0.35, 90, lambda w: (D.boots(w, 0.0), D.bag(w, -0.52, "#5B6250")))
    p.put("ob_p_shelf_b", (4.7, 0, 4.9), -90)
    D.rug(k, -18.6, -16.0, 4.4, 6.4, "#5B6250", "#C9B295")
    pb.cot(k, (-18.9, 0, 4.0), 90)
    k.collide((0.9, 0.5, 2.0), (-18.9, 0.25, 4.0))
    D.wall(k, -12.1, 3.1, -90, lambda w: (D.jerrycans(w, -0.2, 3, "#8A5A34"), D.trunk(w, 0.85, color="#5B6250")), solid=(1.9, 0.4, 0.4))
    b = Mesh()  # flat on the leaning wall over them
    pb.notice_board(b, (0, 0, 0), 0, ("b_ore", "b_cards", "b_map"), cols=3, w=1.1, h=0.5)
    k.merge(b, (-12 - (1.85 - KNEE) * LEAN / (H - KNEE) - 0.004, 1.85, 2.0), ry(-90) @ rx(SLOPE))
    b = Mesh()
    D.picture(b, 0, 0, 1.0, 0.62, 1)
    k.merge(b, (1.2, 1.9, 8.6 + (1.9 - KNEE) * LEAN / (H - KNEE) + 0.004), rx(SLOPE))
    p.own_mesh("belongings", k, far=45, indoors=True)
    # stash
    for x, y, z, c, a in ((3.8, 0, 11.2, "white", 3), (3.8, 1.25, 11.2, "orange", -6), (2.3, 0, 11.6, "teal", 8), (4.2, 0, 9.6, "green", 0)):
        p.put(f"pr_crate_{c}", (x, y, z), a, tint="#A89A88")
    p.put("ob_p_lockers_kit", (0.4, 0, 12.3), 180)
    p.point("term_stash", "terminal", (0.4, 0, 11.4), 1.4, label="Hidden goods")
    # what came in last night, still out by the front door
    for x, z, y, c, a in ((-21.6, -6.2, 0, "green", 4), (-21.5, -7.6, 0, "white", -8), (-21.6, -6.9, 1.25, "orange", 12)):
        p.put(f"pr_crate_{c}", (x, y, z), a, tint="#A89A88")
    p.put("ob_p_barrier", (-13.4, 0, -8.8), 14)
    p.put("ob_p_wheels", (8.2, 0, -5.0), 180)
    for x, z, c in ((-20.2, -8.9, "#8E8E86"), (-19.5, -9.4, "#C07A50"), (11.6, -5.3, "#6F7A70")):
        p.put("pr_drum", (x, 0, z), tint=c)
    # second link and the broken room
    p.put("pr_tool_cart_red", (8.4, 0, -0.6), 185)
    p.put("ob_p_generator", (20.4, 0, -1.2), 180, tint="#C9A48C")
    p.put("pr_crate_white", (16.0, 0, -5.8), 24)
    p.point("term_repair", "terminal", (18.6, 0, -2.8), 1.7, label="Repair, cash first")
    p.put("pr_drum", (-6.4, 0, -11.2), tint="#C07A50")
    p.put("pr_drum", (-7.1, 0, -11.4), tint="#8E8E86")
    p.put("ob_p_hand_pump", (-6.23, 0.89, -11.12))
    p.point("term_fuel", "terminal", (-6.8, 0, -9.9), 1.8, label="Fuel by the drum")
    # the way the sledges come in over the snow, from behind
    waymarks(p, "way_south", [(-9, 18.5), (-10, 30), (-4, 44), (9, 62)])
    waymarks(p, "way_east", [(43, 5.6), (52, 7.5), (64, 14)])
    p.spawn("npc_lookout", (-17.6, 0, 3.0), 0)
    p.spawn("npc_fence", (3.8, 0, 3.2), 90)
    p.spawn("back_way", (18.4, 0, -9.6), 180)
    for n, a in (("front", (-20, -12, 0, 8)), ("link_a", (-11.4, -3.4, 4, 8)), ("den", (-2.8, 5.2, -4, 8)), ("link_b", (5.8, 13.8, -4, 0)), ("stash", (-2.8, 5.2, 8.6, 12.6))):
        inside(p, n, *a, color="#FFAE62", energy=1.7)
    p.light((18.4, 2.4, -4), "#9FC4DA", 1.8, 9, far=60)
    ground(p, "#E9F3FA", clear=66, amp=6, seed=33, mat="white")
    p.view("outside", (-40, 19, -58), (0, 2, 0), 56)
    p.view("den", (4.2, 1.75, -2.6), (-1.6, 1.1, 7.0), 84)
    p.view("broken", (11.5, 2.4, -17.5), (18.6, 2.2, -5), 72)
    p.view("front", (-19.2, 1.75, 1.0), (-13, 1.0, 6.4), 84)
    return p
