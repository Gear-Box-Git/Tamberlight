"""The Ring's lodgings, on the gallery over the Long Table: beds in the wall, a wardrobe, a gun wall, a trophy shelf and a job screen.

This is where new players wake and where anyone brought home appears (`arrive_1` to `arrive_12`), looking down into the hall.
Across the gallery: the glass rail at x = 6.4, free floor to 12.2, then the front of the beds. The ceiling comes down to the wall
behind them, so nothing stands deeper than x = 14.5. Bays 10 to 13 of the hall; the stair down is just past the last.
"""
import numpy as np

from ..kit.mesh import Mesh
from ..kits import concourse as cc
from ..kits import props as pp
from ..kit.place import Kit
from ..kits.concourse import GY
from .corrin_hall import mid, put
from .corrin_hall_fill import OUT, bay, lamp

KIT = Kit("corrin_hall_parts")       # what stands in the hall more than once
FRONT, BACK = 12.3, 14.46           # of the beds
BEDS = (11, 12)                      # bays with beds: four across and two high in each
W, H0, H1, TOP = 1.16, 0.34, 1.5, 2.5   # of a bed: its width, the floors of both rows, the top of the upper
ACROSS = [-2.07, -0.69, 0.69, 2.07]  # middles of the four, along the wheel


def bed(m, z, y, dye, curtain):
    """One bed in the wall: an opening 1.16 by 0.96 m, a mattress that runs in from it, a lamp at the far end."""
    a, b, h = z - W / 2, z + W / 2, 0.94
    y += GY
    m.slab("timber_pale", FRONT + 0.02, BACK, y, y + 0.04, a, b, bevel=0)
    m.slab("satin", FRONT + 0.02, BACK, y + h, y + h + 0.03, a, b, bevel=0)
    for s, zz in ((1, a), (-1, b)):
        m.slab("timber_pale", FRONT + 0.02, BACK, y, y + h, *sorted((zz - s * 0.03, zz)), bevel=0)
    m.slab("satin", BACK - 0.03, BACK, y, y + h, a, b, bevel=0)
    m.box("cloth", (2.0, 0.14, W - 0.1), (FRONT + 1.08, y + 0.11, z), bevel=0.04, color="#E4DFD2")
    m.box("cloth", (1.35, 0.06, W - 0.06), (FRONT + 0.78, y + 0.2, z), bevel=0.025, color=dye)      # the blanket, turned down
    m.box("cloth", (0.16, 0.07, W - 0.06), (FRONT + 1.5, y + 0.205, z), bevel=0.025, color="#EFEBE0")
    m.box("cloth", (0.36, 0.11, 0.6), (BACK - 0.32, y + 0.235, z), bevel=0.045, color="#F2EEE4")
    m.box("lamp_warm", (0.02, 0.05, 0.5), (BACK - 0.045, y + 0.78, z), bevel=0.004, color=0.5)
    m.box("timber_pale", (0.16, 0.02, 0.5), (BACK - 0.11, y + 0.55, z), bevel=0.004)
    if curtain:  # drawn most of the way: someone is asleep
        pts, k = [], 22
        for i in range(k + 1):
            pts.append((a + 0.02 + (W - 0.3) * i / k, FRONT + 0.05 + 0.022 * np.sin(i * 2.2)))
        p = np.array(pts)
        for side in (-1, 1):
            m.sheet("cloth", lambda u, v, q=side: (np.interp(u * k, range(k + 1), p[:, 1]) + q * 0.003, y + 0.04 + (h - 0.08) * v, np.interp(u * k, range(k + 1), p[:, 0])), 44, 1, color="#5B6B62")
    m.rod("steel_clean", (FRONT + 0.05, y + h - 0.03, a), (FRONT + 0.05, y + h - 0.03, b), 0.008, seg=8)


def number(m, z, y, n):
    m.box("sign_amber", (0.006, 0.12, 0.12), (FRONT - 0.034, GY + y + 1.015, z - W / 2 + 0.09), bevel=0)
    m.text("black", str(n), 0.075, (FRONT - 0.0375, GY + y + 0.9775, z - W / 2 + 0.09), OUT, 0.0)


def front(m):
    """The timber face round eight openings, with a ladder's rungs between each pair."""
    x0, x1 = FRONT - 0.03, FRONT + 0.03
    y0, y1 = GY, GY + TOP + 0.14
    edges = [-2.94] + [z + s * W / 2 for z in ACROSS for s in (-1, 1)] + [2.94]
    for a, b in zip(edges[::2], edges[1::2]):
        m.slab("timber", x0, x1, y0, y1, a, b, bevel=0)
    for z in ACROSS:
        for a, b in ((0, H0), (H0 + 0.94, H1), (H1 + 0.94, TOP + 0.14)):
            m.slab("timber", x0, x1, y0 + a, y0 + b, z - W / 2, z + W / 2, bevel=0)
        for y in (H0, H1):  # a pale edge round each opening
            for s in (-1, 1):
                m.slab("satin", x0 - 0.012, x1, y0 + y, y0 + y + 0.94, *sorted((z + s * W / 2, z + s * (W / 2 - 0.025))), bevel=0)
            m.slab("satin", x0 - 0.012, x1, y0 + y + 0.915, y0 + y + 0.94, z - W / 2, z + W / 2, bevel=0)
            m.slab("satin", x0 - 0.03, x1, y0 + y, y0 + y + 0.045, z - W / 2, z + W / 2, bevel=0.006)
    for z in ((ACROSS[0] + ACROSS[1]) / 2, (ACROSS[2] + ACROSS[3]) / 2):  # steps up to the upper row
        for k in range(4):
            y = y0 + 0.36 + 0.34 * k
            m.box("steel_clean", (0.1, 0.03, 0.2), (x0 - 0.05, y, z), bevel=0.006)
        m.rod("steel_clean", (x0 - 0.06, y0 + 1.62, z), (x0 - 0.06, y0 + 2.3, z), 0.014, seg=12, caps=True)
        for y in (1.66, 2.26):
            m.rod("steel_clean", (x0 - 0.06, y0 + y, z), (x0 + 0.01, y0 + y, z), 0.01, seg=8)
    m.slab("steel_clean", x0 - 0.012, x0, y0, y0 + 0.12, -2.94, 2.94, bevel=0)
    m.slab("timber", x0, BACK, y1 - 0.03, y1, -2.94, 2.94, bevel=0)
    for z in (-2.94, 2.94):
        m.slab("timber", x0, BACK, y0, y1, z - 0.03, z + 0.03, bevel=0)
    m.slab("lamp_warm", x0 - 0.035, x0 - 0.01, y1 - 0.06, y1 - 0.04, -2.9, 2.9, bevel=0, color=0.5)
    m.slab("timber", x0 - 0.05, x0, y1 - 0.04, y1 + 0.02, -2.97, 2.97, bevel=0.006)
    for z in (-1.47, 1.47):
        m.collide((BACK - x0, TOP + 0.14, 2.94), ((BACK + x0) / 2, GY + (TOP + 0.14) / 2, z))


def wall(m, sign, under):
    """A timber back for the things that stand in the two outer bays, with its name along the top."""
    y1 = GY + TOP
    for mat, x0, x1, a, b, half, k in (("timber_pale", BACK, BACK + 0.06, GY, y1, 2.97, {}), ("steel_clean", BACK - 0.012, BACK, GY, GY + 0.12, 2.97, {}),
                                       ("timber", BACK - 0.34, BACK + 0.06, y1, y1 + 0.05, 2.97, {}), ("timber", BACK - 0.34, BACK - 0.3, y1 - 0.2, y1, 2.97, {}),
                                       ("lamp_warm", BACK - 0.28, BACK - 0.24, y1 - 0.03, y1 - 0.005, 2.8, {"color": 0.5})):
        cc.along(m, mat, (x1 - x0, b - a, 2 * half), ((x0 + x1) / 2, (a + b) / 2, 0), **k)  # in lengths, or the name hangs below its board: the floor curves
    m.text("sign_ink", sign, 0.12, (BACK - 0.3415, y1 - 0.16, 0), OUT, 0.0, track=0.02)
    for z in (-1.48, 1.48):
        m.collide((0.3, TOP, 2.96), (BACK + 0.15, GY + TOP / 2, z))


def job_screen(m, z):
    """The screen of work on offer, on the wall, with a shelf of papers under it."""
    m.box("steel_dark", (0.05, 0.84, 1.34), (BACK - 0.025, GY + 1.5, z), bevel=0.008)
    from ..kit.screens import page
    page(m, "jobs", (1.22, 0.72), (BACK - 0.0525, GY + 1.5, z), OUT)
    m.box("timber", (0.3, 0.035, 1.5), (BACK - 0.15, GY + 0.92, z), bevel=0.005)
    for s in (-0.6, 0.6):
        m.box("steel_dark", (0.24, 0.16, 0.02), (BACK - 0.12, GY + 0.825, z + s), bevel=0.003)
    m.collide((0.3, 0.94, 1.5), (BACK - 0.15, GY + 0.47, z))


@cc.bent("ch_beds", far=90, kit=KIT)
def beds(m):
    front(m)
    dyes = ("#3F5A66", "#8A5A2C", "#5F6B4A", "#7A3B2C", "#4C5A66", "#8C6A3E")
    for k, (z, y) in enumerate((z, y) for z in ACROSS for y in (H0, H1)):
        bed(m, z, y, dyes[k * 5 % 6], k in (3, 6))


def build(p):
    n = 0
    for i in BEDS:
        put(p, "ch_beds", mid(i))
        m = Mesh()
        for z in ACROSS:
            for y in (H0, H1):
                n += 1
                number(m, z, y, n)
        bay(p, f"bed_numbers_{i - 10}", m, i, far=40, shadow=False)
        for k, z in enumerate(ACROSS):
            b = 1 + k + 4 * (i - BEDS[0])
            p.point(f"bed_{b}", "bed", cc.stand(mid(i) + z, 11.75, GY)[0], 1.0, label="Sleep")
        lamp(p, mid(i), 10.6, GY + 3.0, "#FFE9CC", 2.0, 5.5, far=60)
    for i, name, sign in ((10, "left", "Yours to keep"), (13, "right", "Ready for the day")):
        m = Mesh()
        wall(m, sign, "")
        if i == 13:
            job_screen(m, 1.85)
        bay(p, f"lodge_wall_{name}", m, i, far=90)
        lamp(p, mid(i), 11.2, GY + 2.7, "#FFE9CC", 1.8, 5.0, far=60)
    for piece, i, z, name, label in (("fl_trophies", 10, -1.5, "term_trophies", "Trophy shelf"), ("fl_wardrobe", 10, 1.3, "term_wardrobe", "Wardrobe"), ("fl_gunwall", 13, -1.3, "term_guns", "Gun wall")):
        put(p, piece, mid(i) + z, BACK - 0.005, GY, yaw=-90)
        p.point(name, "terminal", cc.stand(mid(i) + z, BACK - 1.45, GY)[0], 1.3, label=label)
    p.point("term_jobs", "terminal", cc.stand(mid(13) + 1.85, BACK - 1.2, GY)[0], 1.3, label="Jobs")
    for k in range(12):  # two rows before the beds, looking along the hall to the lifts
        at, _ = cc.stand(18.9 + 2.0 * (k // 2) + 0.9 * (k % 2), (10.9, 9.7)[k % 2], GY + 0.02)
        p.spawn(f"arrive_{k + 1}", at, 22)
    m = Mesh()  # the name, hung over the middle of the beds and read from the gallery and from below
    cc.hanging(m, 3.0, 0.5, ([("words", "Ring Lodgings")], [("words", "Ring Lodgings")]), 1.0)
    q = Mesh()
    at, rot = cc.stand(24.0, FRONT - 0.3, 8.36)
    q.merge(m, at, rot @ OUT)
    p.own_mesh("lodge_sign", q, solid=False, shadow=False)
