"""Clinic on Sill: a ribbed limpet clamped to the ice, one round ward, with a smaller shell behind for the staff."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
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
    return [h[1:] for h in holes], fn


def build():
    p = Place("reefwright_limpet", [rf.KIT, rg.KIT])
    rg.slab(p, "ground", 26, 34, (0, 0, -8), tone=(0.72, 0.75, 0.77), seed=5, group="hull", over=drift.lie(p, drift.ICE), pad_z=46)
    rg.pad(p, (0, 0, 46), 0, over=drift.lie(p, drift.ICE))
    ((f0, f1), (b0, b1)), ward = limpet(p, "ward", 13.5, 8.2, (0, 0, 0), 18, [(0, 2.6, 2.6), (180, 2.0, 2.4)], 1)
    ((s0, s1),), staff = limpet(p, "staff_shell", 6.6, 5.0, BACK, 12, [(0, 2.0, 2.4)], 2)
    rg.porch(p, "ward", 0, f1 - 0.9, f0 + 2.4, 2.6, 2.6, room=ward)            # airlock, wide enough for a stretcher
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
