"""Clinic on Sill: a ribbed limpet clamped to the ice, one round ward, with a smaller shell behind for the staff."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits import reefwright_rooms as rr
from ..kits import props
from ..kits.reefwright_ground import pol

BACK = np.array([0, 0, -22.5])


def limpet(p, name, R, H, axis, ridges, doors, seed):
    fn = rg.dome(R, H, ridges, 0.045, 0.85, axis)
    holes = [rg.door_hole(fn, a, w, h, axis) for a, w, h in doors]
    m = Mesh()
    ridge = lambda U, V: 0.72 + 0.28 * np.cos(np.radians(V) * ridges) * (1 - 0.6 * U) + 0.08 * np.sin(U * 60)
    c = np.asarray(axis, float) - [0, 1.5, 0]
    e = 0.36 if R > 10 else 0.41  # the boxes part here: steeper than 50 degrees below, less than 40 above
    rg.crust(m, fn, (0, 0.93), (-180, 180), c, 0.5, out=(0.80, 0.80, 0.78), out_fn=ridge, ins_fn=lambda U, V: 0.8 + 0.25 * np.cos(np.radians(V) * ridges),
             bu=np.array([0, 0.09, 0.18, 0.27, e, e + 0.14, e + 0.28, e + 0.42, 0.93]), bv=36, low=2, doors=[h[0] for h in holes], arches=[(*d, axis) for d in doors])
    u = np.linspace(0, 0.93, 28)
    for a in np.arange(0, 360, 360 / ridges):  # ribs outside, ribs of light inside
        if min(abs((a - d[0] + 180) % 360 - 180) for d in doors) < math.degrees(2.2 / R):
            continue
        q = fn(u, 0 * u + a)
        rf.vine(m, rf.SHELL, c + (q - c) * (1 + 0.5 / R), 0.05 * R * (1.1 - u) * 0.55, 18, rf.BONE)
        rg.solid_along(m, c + (q - c) * (1 + 0.5 / R), 0.05 * R * (1.1 - u) * 0.55)
        thick = 0.022 * R * (1.15 - u)
        rf.vine(m, rf.SHELL, c + (q - c) * (1 - 0.004), thick, 18, rf.BONE_DIM)
        rg.solid_along(m, c + (q - c) * (1 - 0.004), thick)
        if round(a / (360 / ridges)) % 2:  # a thread of light let into the face of the rib, floor to crown
            t = np.gradient(q, axis=0)
            n = np.cross(t, np.cross(t, q - c))
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            face = c + (q - c) * (1 - 0.004) + n * thick[:, None]
            rf.vine(m, "steel_dark", face, 0.032, 8, 0.5, exact=True)
            rf.vine(m, "screen_lit", face + n * 0.028, 0.016, 8, exact=True)
    e = np.linspace(0, 360, 49)
    ring = fn(0 * e + 0.93, e)
    rf.vine(m, rf.SHELL, ring, 0.028 * R, 20, rf.BONE)
    over = ring + (ring - c) / np.linalg.norm(ring - c, axis=1, keepdims=True) * 0.52
    rf.surf(m, rf.SHELL, lambda U, V: ring[V.astype(int)] * (1 - U[..., None]) + over[V.astype(int)] * U[..., None], np.array([-0.05, 1.0]), np.arange(49), ring.mean(0), True, color=rf.BONE_DIM)
    hub = ring.mean(0) + [0, 0.045 * R, 0]
    for k in range(0, 48, 12):  # bars that carry the lamp
        rf.vine(m, rf.SHELL, [ring[k], (ring[k] + hub) / 2 + [0, 0.012 * R, 0], hub], [0.07, 0.05, 0.06], 12, rf.BONE)
    top = ring.mean(0)
    rf.surf(m, "glass", lambda U, V: top + (ring[V.astype(int)] - top) * U[..., None] + [0, 1, 0] * ((1 - U ** 2) * 0.05 * R)[..., None],
            np.linspace(0, 1, 5), np.arange(49), top - [0, 9, 0])
    m.collide((0.3 * R, 0.4, 0.3 * R), top + [0, 0.4, 0])
    rg.two_skins(p, name, m, fn, c, (0, 0.93), ("concrete", (0.68, 0.71, 0.73), axis[1]))
    return [h[1:] for h in holes], fn, [h[0] for h in holes]


def live(p, ward, staff):
    """What the staff have in their own room, and what makes the ward less bare. Ribs stand every 30 degrees in the one and every 20 in the other."""
    c, thing = rr.cell, rr.thing
    m = Mesh()

    def wall(a, fn, *args, x=0.0, **k):
        q = Mesh()
        with rr.thrift(0.003):
            fn(q, x, *args, **k)
        rr.Dome(*((staff[0], 5.0, a, BACK, staff[1]) if room else (ward[0], 8.2, a, (0, 0, 0), ward[1]))).fix(m, q)

    def floor(fn, at, yaw, *args, **k):
        q = Mesh()
        with rr.thrift(0.003):
            fn(q, *args, **k)
        m.merge(q, np.asarray(at, float) + (BACK if room else 0), ry(yaw))
    room = True
    floor(rr.rug, (0, 0, -0.2), 0, 3.3, 2.9, rr.SEA, rr.SAND, 7)
    for a, tone in ((90, rr.RUST), (-90, rr.WEED), (180, rr.INDIGO)):
        floor(rr.rug, pol(3.45, a), a + 180, 1.8, 0.85, tone, rr.SAND)
    # by each bed: a doctor with too many books, a nurse who knits, and one who grows things under the lamp
    floor(rr.chest, pol(4.75, 113.5), 293, "#3E4A58", 0.8, 0.42, 0.42, top=(rr.books(6, 2, False),))
    floor(rr.floor_lamp, pol(4.75, 70), 265)
    floor(rr.boots, pol(3.75, 71), 200)
    wall(75, rr.hanging, 2.75, 1.2, 1.15, rr.INDIGO, (rr.SEA, rr.SAND, rr.RUST), "moon", 3)
    wall(105, rr.shelf, 2.0, 1.1, [rr.books(7, 4), rr.books(5, 5)])
    floor(rr.basket, pol(4.7, 157.5), 0, 0.26, 0.36, "cloth", 4)
    floor(rr.chest, pol(4.75, -156.5), 24, "#8E5A3C", 0.8, 0.42, 0.42, top=(thing(rr.fold, 0, 5, 0.30, 0.24),))
    wall(165, rr.hanging, 2.75, 1.3, 1.15, "#5A3A2C", (rr.SAND, rr.RUST, rr.SEA), "scales", 5)
    wall(-165, rr.shelf, 2.0, 1.1, [rr.shells(3), rr.figure(), thing(rr.spool, 0, "#A5452E", 0.04, 0.08)])
    floor(rr.side_table, pol(4.8, -71.5), 0, things=(thing(props.plant, 0, 0.9, 3),))
    floor(rr.basket, pol(4.75, -111), 0, 0.24, 0.32, "weed", 2)
    wall(-75, rr.shelf, 2.0, 1.1, [thing(rr.pot, 0, 0.07, 0.12), thing(props.plant, 0, 0.55, 6), thing(rr.pot, 0, 0.06, 0.1, "#5E7F80")])
    wall(-105, rr.hanging, 2.75, 1.2, 1.15, "#3A4A3E", (rr.WEED, rr.SAND, rr.SEA), "waves", 2)
    wall(135, rr.washstand)
    wall(135, rr.lamp, 1.95)
    wall(-135, rr.trellis, 1.9, 1.7, 3)
    wall(51, rr.pegs, 1.9, [("coat", "#DDD6C6"), ("coat", "#B08A4A"), ("bag", "#7E2E22")], 0.42)
    wall(-22, rr.pegs, 1.9, [("coat", "#46606E"), ("hat", "#8C8377"), ("coat", "#DDD6C6")], 0.42)
    wall(-51, rr.tools, 2.35, ["pan", "ladle", "pan", "ladle"])
    wall(-45, rr.shelf, 1.55, 1.7, [c("food", 0), c("food", 1), c("food", 2), c("food", 4)])
    wall(-45, rr.shelf, 1.05, 1.7, [c("food", 3), thing(props.kettle, 20, "#8A5238"), c("food", 5), c("food", 1)])
    p.own_mesh("live_staff", m, far=60)
    for a, r, y in ((-90, 3.9, 2.3), (135, 4.2, 2.2), (-45, 4.0, 2.4)):
        p.light(BACK + pol(r, a, y), "#FFC98A", 1.8, 4.5, far=40)

    room, m = False, Mesh()
    for a in (64, 96, -64, -96):
        floor(rr.screen, pol(9.7, a), a + 90, 2.0, 1.9, "#7E9A94", "#DDD6C6", seed=a % 7)
    for i, a in enumerate((50, 110, -50, -110)):
        wall(a, rr.hanging, 4.1, 2.2, 1.9, ("#54706E", "#4A5A70")[i % 2], (rr.SAND, "#A9BDB8", rr.SEA), ("moon", "waves")[i % 2], i)
    for i, a in enumerate((70, 90, -70, -90)):
        wall(a, rr.shelf, 2.25, 1.6, [c("clinic", i), c("clinic", i + 1), c("clinic", i + 3)])
    for a, s in ((129.5, 1), (-129.5, 2)):
        wall(a, rr.trellis, 2.4, 2.2, s)
    wall(170, rr.pegs, 1.9, [("coat", "#DDD6C6"), ("coat", "#DDD6C6"), None, ("bag", "#7E2E22")], 0.45)
    wall(-170, rr.notices, 1.65, [("forms", "reef_intake"), ("forms", "sick_chart"), ("forms", "reef_intake")], 1.25, 0.64)
    wall(-170, rr.lamp, 2.3)
    wall(-10.8, rr.pegs, 1.95, [("coat", "#B08A4A"), ("coat", "#46606E"), ("scarf", "#A5452E"), ("coat", "#B08A4A"), None], 0.45, x=-0.3)
    wall(28, rr.washstand)
    wall(28, rr.lamp, 1.95)
    wall(-30, rr.net, 3.4, 2.6, 1.6, 5, 3)
    for a in (80, -80, 48, -48):
        floor(rr.side_table, pol(9.3, a + (9.6 if a > 0 else -9.6)), a, things=(thing(props.mug, 20, "#7E9A94"),) if a % 3 else (thing(rr.bottle, 0, "#6E4A2C"),))
    floor(rr.basket, pol(10.6, 164), 0, 0.28, 0.42, "cloth", 5)
    p.own_mesh("live_ward", m, far=80)

    # outside the airlock: somewhere to knock off the ice, and the sledge the patients come on
    m = Mesh()
    z = PORCH + 1.5
    with rr.thrift(0.003):
        rr.mat(m, 2.1, 0.8, (0, 0, z))
        q = Mesh()
        rr.bundle(q, 1.9, 1.0, 0.75, 2)
        m.merge(q, (-3.6, 0, z - 0.6), ry(98))
        q = Mesh()
        rr.floor_lamp(q, 1.9)
        m.merge(q, (-1.95, 0, z - 0.7), ry(60))
        q = Mesh()
        rr.chest(q, "#7E2E22", 1.0, 0.48, 0.48)
        m.merge(q, (-2.4, 0, z + 0.9), ry(70))
    p.own_mesh("entry", m, far=90)
    p.light((-1.7, 2.1, z - 0.4), "#FFC98A", 2.5, 5, far=80)


def build():
    p = Place("reefwright_limpet", [rf.KIT, rg.KIT])
    rg.slab(p, "ground", 26, 34, (0, 0, -8), tone=(0.72, 0.75, 0.77), seed=5, group="hull", over=drift.lie(p, drift.ICE), pad_z=46)
    rg.pad(p, (0, 0, 46), 0, over=drift.lie(p, drift.ICE))
    ((f0, f1), (b0, b1)), ward, ward_holes = limpet(p, "ward", 13.5, 8.2, (0, 0, 0), 18, [(0, 2.6, 2.6), (180, 2.0, 2.4)], 1)
    ((s0, s1),), staff, staff_holes = limpet(p, "staff_shell", 6.6, 5.0, BACK, 12, [(0, 2.0, 2.4)], 2)
    global PORCH
    PORCH = f0 + 2.4
    rg.porch(p, "ward", 0, f1 - 0.9, PORCH, 2.6, 2.6, room=ward)            # airlock, wide enough for a stretcher
    # link between the shells, from the staff shell's front to the back of the ward
    rg.porch(p, "staff", 0, s1 - 1.25, -BACK[2] - b1 + 0.7, axis=BACK, lock=False, inner=True, room=staff)

    for i, a in enumerate((48, 80, 112, -48, -80, -112)):
        p.put("rf_medbed", pol(9.6, a), a + 180)
        p.point(f"bed_{i + 1}", "bed", pol(8.0, a), 1.5, label="Medical bed")
    p.put("rf_pool", (0, 0, 0), 0, scale=0.9)
    p.put("rf_lantern", (0, 8.75 - 8.1 * 0.36, 0), 0, scale=0.36, solid=False)
    p.put("rf_counter_clinic", pol(9.2, 150), 330)
    p.put("rf_niches_clinic", pol(10.9, 150), 330)
    p.point("term_clinic", "terminal", pol(7.9, 150), 1.6, label="Clinic")
    p.put("rf_screen_help", pol(9.8, -150), 30)
    p.point("term_jobs", "terminal", pol(8.8, -150), 1.6, label="Rescue calls")
    for a in (20, -20, 25, -25):
        p.put("rf_stool", pol(7.4 if abs(a) == 20 else 9.0, a), a)
    for i, a in enumerate((90, -90, 180)):
        q = BACK + pol(4.6, a)
        p.put("rf_bunk", q, a + 180)
        p.point(f"bed_staff_{i + 1}", "bed", BACK + pol(3.3, a), 1.5, label="Sleep")
    p.put("rf_table_meal", BACK + [0, 0, -0.2], 0)
    for a in (45, 225):
        p.put("rf_stool", BACK + [0, 0, -0.2] + pol(1.1, a), a)

    live(p, (ward, ward_holes), (staff, staff_holes))
    for a, r in ((62, 21), (-62, 21)):  # flares for a bad landing
        p.put("rg_beacon", pol(r, a), a)
    for a in (14, -14):
        p.put("rg_lamp", pol(20, a), 180 - a * 3)
    p.put("rf_gourd", pol(18, 95), -85, scale=0.85)
    p.put("rf_gourd", pol(19, 108), -72, scale=0.75)
    p.put("rf_scale_stack", pol(18, -100), 80)

    for a in (60, 180, -60):
        p.light(pol(5.5, a, 5.0), "#E4F0F6", 15, 10, shadow=a == 180, far=70)
    p.light((0, 3.0, 0), "#FFE2BC", 2, 7, far=60)
    p.light(BACK + [0, 3.2, 0], "#FFE2BC", 8, 7.4, far=60)
    for a in (14, -14):
        p.light(pol(18.6, a, 4.2), "#FFC98A", 3, 12, far=120)
    p.probe((0, 4, 0), (26, 9, 26), "#A8B2B4", 0.8)
    p.spawn("front", pol(24, 0), 0)
    p.spawn("npc_medic", pol(6.0, 100), 280)
    rg.indoors(p, "interior_ward", (0, 4.2, 0), (26, 8.4, 26))
    rg.indoors(p, "interior_staff", BACK + [0, 2.6, 0], (12.6, 5.2, 12.6))
    p.view("outside", (25, 11, 36), (-1, 3, -4), 68)
    p.view("inside", pol(9.5, 14, 1.7), (-1.5, 2.6, -4), 85)
    p.view("staff", BACK + [0.6, 1.7, 4.0], BACK + [-1, 1.2, -4], 85)
    return p
