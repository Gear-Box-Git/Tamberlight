"""What stands in the arrivals hall: the shops, the lifts, the Long Table, seats and trees, signs, lamps and people.
Shops are drawn flat, each round the middle of its own bay, facing the hall (-X), and rolled round the wheel with it."""
import heapq
import math

import numpy as np

from ..kit.borrow import garment, gear
from ..kit.mesh import I3, SERIF, Mesh, rx, ry, rz
from ..kits import concourse as cc
from ..kits import props as pp
from ..kits import salon
from ..kits.concourse import BAY, FLEET, GX, GY, PX, SPRING, SX, WL, WR, curve, stand
from ..vantry import goods as gd
from .corrin_hall import CAFE, END, add, mid, put, spot

OUT, IN = ry(-90), ry(90)     # facing the hall, and facing away from it
BACK = WR - 0.05              # the shops' back wall


def bay(p, name, m, i, far=0.0, shadow=True, indoors=False):
    """A mesh drawn round the middle of bay i, rolled round the wheel and put there."""
    at, rot = stand(mid(i))
    p.own_mesh(name, Mesh().merge(curve(m), at, rot), far=far, shadow=shadow, indoors=indoors)


def lamp(p, s, x, y, *a, aim=None, **k):
    at, rot = stand(s, x, y)
    if aim is not None:
        k["aim"] = rot @ np.asarray(aim, float)
    p.light(at, *a, **k)


def point(p, name, kind, s, x, radius, label):
    p.point(name, kind, spot(s, x), radius, label=label)


def counter(m, x, z0, z1, top="timber_pale", front="white_panel", h=0.98, d=0.62):
    """Shop counter along z: a kick, a panelled front to the hall, and a top that overhangs."""
    c, w = (z0 + z1) / 2, z1 - z0
    m.box(front, (d - 0.06, h - 0.14, w), (x + 0.02, 0.1 + (h - 0.14) / 2, c), bevel=0.008)
    m.box("steel_dark", (d - 0.16, 0.13, w - 0.04), (x + 0.04, 0.035, c), bevel=0)
    m.box(top, (d + 0.06, 0.04, w + 0.06), (x, h - 0.02, c), bevel=0.01)
    n = max(1, round(w / 0.7))
    for i in range(1, n):
        m.box("steel_dark", (0.004, h - 0.2, 0.012), (x - d / 2 + 0.049, 0.1 + (h - 0.14) / 2, z0 + w * i / n), bevel=0)
    k = max(1, round(w / 2))
    for i in range(k):
        m.collide((d + 0.06, h, w / k), (x, h / 2, z0 + w * (i + 0.5) / k))


def till(m, x, z, h=0.98):
    """A till: a tilted screen for the seller and a pad for the buyer."""
    m.box("steel_dark", (0.22, 0.05, 0.3), (x + 0.05, h + 0.025, z), bevel=0.01)
    q = ry(90) @ rx(-25)
    m.box("steel_dark", (0.36, 0.25, 0.02), (x + 0.02, h + 0.2, z), q, bevel=0.006)
    m.box("screen_page", (0.32, 0.21, 0.002), np.array([x + 0.02, h + 0.2, z]) + q @ np.array([0, 0, 0.0115]), q, bevel=0)
    m.text("screen_ink", "READY", 0.04, np.array([x + 0.02, h + 0.2, z]) + q @ np.array([0, -0.02, 0.013]), q, 0.0)
    m.box("steel_dark", (0.05, 0.16, 0.05), (x + 0.05, h + 0.1, z), bevel=0.004)


def shop(p, i, key, name, board, ink, base, wall="blue_grey", tone=1.0):
    """The shell of shop i: front, painted walls, spots, and its light."""
    bay(p, f"front_{key}", cc.shop_front(name, board, ink, base), i)
    lamp(p, mid(i), 11.2, 3.4, "#FFF0DC", 2.6, 6.5, far=70)
    m = Mesh()
    for x in (9.6, 12.6):
        for z in (-1.4, 1.4):
            m.cyl("white_panel", 0.09, 0.02, (x, GY - 0.42, z), seg=20)
            m.cyl("lamp_warm", 0.065, 0.004, (x, GY - 0.424, z), seg=20, color=0.6)
    h = GY - 0.4
    cc.along(m, wall, (0.02, h, 5.84), (BACK - 0.01, h / 2, 0), skip="+x-y+y-z+z", color=tone)
    for z in (-1, 1):
        m.box(wall, (BACK - SX - 0.25, h, 0.02), ((BACK + SX + 0.25) / 2, h / 2, z * 2.89), bevel=0, color=tone)
        m.box("steel_dark", (BACK - SX - 0.25, 0.1, 0.03), ((BACK + SX + 0.25) / 2, 0.05, z * 2.875), bevel=0)
    bay(p, f"spots_{key}", m, i, far=60, shadow=False)


def outfitter(p, i):
    shop(p, i, "outfitter", "Tully & Daughter, Outfitters", "teal", "sign_ink", "teal", "teal", 1.6)
    m, g = Mesh(), np.random.default_rng(1)
    counter(m, 12.6, -2.3, -0.4)
    till(m, 12.6, -1.9)
    gd.place(m, "folded", (12.55, 0.98, -0.9), -90, "#4C5A66")
    gd.shelves(m, 2.4, (BACK - 0.02, 0, -1.5), g, ["folded", "boots", "folded", "bolt"], rot=OUT)
    # two rails of work clothes down the side wall
    for z, dyes in ((2.35, ("#4C5A66", "#8C6A3E", "#5F6B4A", "#7A3B2C", "#3C4650", "#B08A4A", "#6B6F72", "#39505C")),):
        m.rod("steel_clean", (11.0, 1.72, z), (14.6, 1.72, z), 0.016, seg=10, caps=True)
        for x in (11.05, 12.8, 14.55):
            m.rod("steel_clean", (x, 0.02, z), (x, 1.72, z), 0.016, seg=10)
            m.box("steel_dark", (0.07, 0.02, 0.5), (x, 0.01, z), bevel=0.004)
        for k, dye in enumerate(dyes):
            x = 11.4 + 0.4 * k
            m.rod("timber", (x, 1.52, z - 0.19), (x, 1.6, z), 0.009, seg=6)
            m.rod("timber", (x, 1.6, z), (x, 1.52, z + 0.19), 0.009, seg=6)
            m.tube("steel_clean", [(x, 1.6, z), (x, 1.69, z), (x, 1.738, z + 0.01), (x, 1.725, z + 0.028)], 0.003, 5)
            m.merge(garment("mf"[k % 2], dye, "jacket" if k % 3 == 1 else "coverall", 2), (x, 1.6, z), ry(90))
        m.collide((3.7, 1.75, 0.5), (12.8, 0.87, z))
    gd.shelves(m, 2.5, (12.9, 0, -2.86), g, [["boots"], ["folded"], ["folded", "bolt"], ["spool", "gloves"]], rot=I3)
    m.box("timber_pale", (0.9, 0.45, 1.5), (10.9, 0.225, 0.2), bevel=0.02)   # a table of folded things in the middle
    for x in (10.68, 11.1):
        for z in (-0.3, 0.2, 0.7):
            gd.place(m, "folded", (x, 0.45, z), 90, ("#8C6A3E", "#39505C", "#7A3B2C", "#C9CDD0", "#5F6B4A", "#54465A")[int(g.integers(6))])
    m.collide((0.9, 0.7, 1.5), (10.9, 0.35, 0.2))
    m.box("steel_dark", (0.04, 1.9, 0.7), (BACK - 0.03, 1.15, 0.75), bevel=0.006)   # mirror
    m.box("steel_bright", (0.006, 1.8, 0.6), (BACK - 0.053, 1.15, 0.75), bevel=0)
    bay(p, "stock_outfitter", m, i, far=45, shadow=False)
    q = Mesh()
    for k, (z, kind) in enumerate(((-1.85, "dray_light"), (-0.55, "reefwright_medium"))):  # suits on stands in the window
        q.merge(cc.mannequin(), (9.15, 0.24, z), ry(90), col=False)
        for part in ("chest", "helmet", "arms", "legs"):
            q.merge(gear(f"armour/{kind}_{part}"), (9.15, 0.24, z), ry(90), col=False)
        q.cyl("white_panel", 0.42, 0.24, (9.15, 0.0, z), seg=36, bevel=0.01)
        q.collide((0.6, 1.9, 0.6), (9.15, 0.95, z))
    bay(p, "suits_outfitter", q, i, far=28, shadow=False)
    point(p, "term_outfitter", "terminal", mid(i) - 1.4, 11.7, 1.8, "Suits and clothes")
    p.spawn("npc_outfitter", spot(mid(i) - 1.4, 13.6), 90)


def gunsmith(p, i):
    shop(p, i, "gunsmith", "Ring Gunsmith", "black", "sign_ink", "steel_dark", "blue_grey", 0.8)
    m, g = Mesh(), np.random.default_rng(2)
    counter(m, 12.4, -2.4, 0.9, top="timber_dark", front="timber")
    till(m, 12.4, 0.5)
    m.box("timber_dark", (0.05, 2.0, 4.6), (BACK - 0.03, 1.75, -0.4), bevel=0.006)
    for y in (0.95, 1.45, 1.95, 2.45):
        m.box("steel_dark", (0.03, 0.03, 4.4), (BACK - 0.07, y, -0.4), bevel=0)
    for k in range(6):  # drawers under the wall of guns
        m.box("timber", (0.4, 0.62, 0.74), (BACK - 0.22, 0.36, -2.3 + 0.76 * k), bevel=0.008)
        for y in (0.2, 0.5):
            m.box("steel_clean", (0.014, 0.016, 0.2), (BACK - 0.43, y, -2.3 + 0.76 * k), bevel=0.003)
    m.collide((0.44, 0.7, 4.6), (BACK - 0.22, 0.35, -0.4))
    # shelves of ammunition down one wall, and the marshals' notice on the other
    for y in (0.3, 0.85, 1.4, 1.95):
        m.box("steel_dark", (3.2, 0.03, 0.34), (12.4, y, 2.7), bevel=0.004)
        x = 10.95
        while x < 13.7:
            w, h = g.uniform(0.16, 0.3), g.uniform(0.12, 0.24)
            c = ("#5F6B4A", "#8C6A3E", "#3C4650", "#A5452E", "#B8923A")[int(g.integers(5))]
            m.box("plastic", (w, h, 0.22), (x + w / 2, y + 0.015 + h / 2, 2.7), bevel=0.006, color=c)
            m.box("plastic", (w + 0.006, 0.02, 0.226), (x + w / 2, y + 0.015 + h * 0.82, 2.7), bevel=0.003, color=c)
            what, load = (("9 MM", "50"), ("12 GAUGE", "25"), (".44 LONG", "20"), ("CELLS", "4"), (".308", "20"), ("SLUGS", "10"))[int(w * 1000) % 6]
            m.text("sign_ink", what, w * 0.17, (x + w / 2, y + 0.015 + h * 0.42, 2.588), ry(180), 0.0)
            m.text("sign_ink", load, w * 0.13, (x + w / 2, y + 0.015 + h * 0.14, 2.588), ry(180), 0.0)
            x += w + g.uniform(0.02, 0.09)
    for x in (10.85, 12.4, 13.95):
        m.box("steel_dark", (0.05, 2.1, 0.34), (x, 1.05, 2.7), bevel=0.004)
    m.collide((3.2, 2.1, 0.4), (12.4, 1.05, 2.7))
    m.printed("corrin", "c_marshal", at=(10.6, 1.6, -2.88), rot=I3)
    m.box("white_panel", (0.5, 0.5, 2.6), (9.3, 0.62, -1.0), bevel=0.01)   # a lit case behind the window
    m.box("glass_hall", (0.46, 0.34, 2.56), (9.3, 1.04, -1.0), bevel=0, skip="-y")
    m.box("cloth", (0.44, 0.01, 2.5), (9.3, 0.876, -1.0), bevel=0, color="#5A2A28")
    m.collide((0.72, 1.2, 2.7), (9.3, 0.6, -1.05))
    bay(p, "stock_gunsmith", m, i, far=45, shadow=False)
    q = Mesh()
    side = ry(-90) @ ry(90)
    for name, y, z in (("ostrell_lr9", 2.26, -1.2), ("kettle_twelve", 1.76, -1.7), ("volt_spark", 1.76, 0.4), ("cal_sporting", 1.26, -0.9), ("ostrell_sg8", 2.26, 0.4), ("harrow_breaker", 1.26, 0.7), ("kettle_lever", 2.26, 1.45), ("reef_fan", 1.76, 1.35), ("volt_long44", 1.76, -0.65)):
        b = gear(f"guns/{name}")
        q.merge(b, (BACK - 0.13, y, z), I3)
    for name, z in (("dray_courier", -1.9), ("cal_regent", -1.2), ("ostrell_p9", -0.5)):
        q.merge(gear(f"guns/{name}"), (9.3, 0.92, z), rz(90))
    bay(p, "guns", q, i, far=13, shadow=False)
    point(p, "term_gunsmith", "terminal", mid(i) - 0.6, 11.5, 1.8, "Guns and parts")
    p.spawn("npc_gunsmith", spot(mid(i) - 0.6, 13.4), 90)


def market(p, i):
    shop(p, i, "market", "Ring Stores", "red", "sign_ink", "timber", "white", np.array([0.78, 0.62, 0.4]))
    m, g = Mesh(), np.random.default_rng(3)
    counter(m, 12.5, -2.3, 0.3)
    till(m, 12.5, -0.1)
    gd.place(m, "dial_scale", (12.5, 0.98, -0.75), -90)
    food = [["sack", "carton", "crate" if "crate" in gd.ITEMS else "carton"], ["tin", "jar", "packet"], ["packet", "caddy", "tin"], ["bottle", "jar", "tin"]]
    food[0] = ["carton"]
    gd.shelves(m, 2.7, (BACK - 0.02, 0, -1.45), g, food, rot=OUT)
    gd.shelves(m, 2.4, (13.3, 0, 2.85), g, [["paint_tin"], ["battery", "toolbox"], ["bulb_box", "reel"], ["lantern", "caddy"]], rot=ry(180))
    gd.shelves(m, 1.9, (9.9, 0, -2.88), g, food, rot=ry(0))
    gd.shelves(m, 2.2, (BACK - 0.02, 0, 1.55), g, [["paint_tin", "battery"], ["pills", "med_box", "bandages"], ["packet", "caddy"], ["jar", "tin"]], rot=OUT)
    m.box("timber", (1.0, 0.5, 1.5), (10.9, 0.25, 0.7), bevel=0.015)   # a table of bread and fruit in the middle
    for z, what in ((0.25, "loaf"), (0.75, "loaf"), (1.2, "bun")):
        for x in (10.62, 10.9, 11.18):
            gd.place(m, what, (x, 0.5, z), 90 * g.random())
    m.collide((1.0, 0.65, 1.5), (10.9, 0.32, 0.7))
    m.printed("corrin", "c_stone", at=(13.6, 1.75, -2.88), rot=I3)
    for k, (f, c) in enumerate((("apple", 0), ("orange", 1), ("tomato", 2))):  # fruit behind the window
        z = -1.7 + 0.72 * k
        gd.basket(m, (8.95, 0.62, z), 0.62, 0.46, 0.14, ry(90))
        gd.pile(m, f, (8.95, 0.66, z), 0.19, 0.27, g)
    m.box("timber", (0.62, 0.05, 2.3), (8.95, 0.595, -0.98), bevel=0.008)
    for z in (-2.05, 0.1):
        m.box("timber", (0.54, 0.57, 0.05), (8.95, 0.285, z), bevel=0.006)
    m.collide((0.64, 0.8, 2.34), (8.95, 0.4, -0.98))
    bay(p, "stock_market", m, i, far=45, shadow=False)
    point(p, "term_port_1", "terminal", mid(i) - 0.9, 11.6, 1.8, "Buy and sell goods")
    p.spawn("npc_market", spot(mid(i) - 0.9, 13.5), 90)


def freight(p, i):
    """Freight desk: open to the hall over two bays, so that crates can be carried straight in to the marked floor."""
    m = Mesh()
    m.box("blue_grey", (0.2, 0.86, 5.0), (SX - 0.02, GY - 0.83, 0), bevel=0.012)
    m.text("sign_ink", "Freight Desk", 0.34, (SX - 0.122, GY - 0.97, 0), OUT, 0.012, track=0.03)
    m.collide((0.2, 0.9, 5.0), (SX, GY - 0.85, 0))
    for z in (-2.42, 2.42):  # the shutter's guides, and the shutter rolled up
        m.box("steel_dark", (0.1, 2.94, 0.1), (SX + 0.06, 1.47, z), bevel=0.006)
        m.collide((0.12, 2.94, 0.12), (SX + 0.06, 1.47, z))
    m.rod("steel_satin", (SX + 0.3, 3.1, -2.4), (SX + 0.3, 3.1, 2.4), 0.2, seg=20, caps=True)
    # the floor that things are handed over on: 3.2 m square, hatched at its edge, crates beside it
    for a, b, c, d in ((8.55, 11.75, -2.3, -2.2), (8.55, 11.75, 0.9, 1.0), (8.55, 8.65, -2.2, 0.9), (11.65, 11.75, -2.2, 0.9)):
        m.box("yellow", (b - a, 0.004, d - c), ((a + b) / 2, 0.002, (c + d) / 2), bevel=0, skip="-y")
    m.text("yellow", "HAND OVER HERE", 0.2, (10.6, 0.002, -0.65), OUT @ rx(-90), 0.0, track=0.05)
    counter(m, 12.9, -2.4, 1.0, top="steel_satin", front="blue_grey")
    till(m, 12.9, 0.6)
    pp.clipboard(m, (12.85, 0.98, -0.4), -80, "deliveries")
    pp.clipboard(m, (12.9, 0.98, -1.5), -95, "deliveries")
    g = np.random.default_rng(5)
    for n, y in enumerate((0.35, 1.25, 2.15)):  # racking behind the counter
        m.box("orange", (0.05, 0.1, 5.4), (BACK - 0.72, y, 0), bevel=0.003)
        m.box("orange", (0.05, 0.1, 5.4), (BACK - 0.08, y, 0), bevel=0.003)
        m.box("timber_pale", (0.72, 0.03, 5.4), (BACK - 0.4, y + 0.06, 0), bevel=0)
        z = -2.6
        while z < 2.4:
            w = g.uniform(0.4, 0.62)
            if g.random() < 0.6:
                pp.carton(m, (BACK - 0.4, y + 0.075, z + w / 2), -90, (w, g.uniform(0.3, 0.55), 0.5), "#A07A4E", ("AIR FILTERS", "TEA", "SEALS", "SEED TRAYS", "LAMP GLASS")[int(g.integers(5))], int(z * 10) + n * 100 + 500)
            else:
                pp.tote(m, (BACK - 0.4, y + 0.075, z + w / 2), -90, (w, 0.36, 0.5), ("#2F5A5C", "#3F4A52", "#7A2F24")[int(g.integers(3))], ("BOOKED", "TO ORU", "TO HALE")[int(g.integers(3))])
            z += w + 0.08
    for z in (-2.72, 0, 2.72):
        for x in (BACK - 0.74, BACK - 0.06):
            m.box("blue_grey", (0.07, 2.9, 0.07), (x, 1.45, z), bevel=0.003)
    m.collide((0.8, 2.9, 5.5), (BACK - 0.4, 1.45, 0))
    for y, x, z, c, a in ((0, 9.0, 1.75, "teal", 3), (0, 9.75, 1.8, "green", -2), (0, 10.5, 1.72, "orange", 1), (0, 9.05, 2.42, "white", -3), (0, 9.8, 2.45, "teal", 2), (1, 9.4, 1.8, "white", 8)):
        pass
    bay(p, "freight_desk", m, i, indoors=True)
    lamp(p, mid(i), 11.0, 3.4, "#F2F5FF", 2.6, 6.5, far=70)
    point(p, "term_port_freight", "terminal", mid(i) - 0.6, 12.05, 1.7, "Freight desk")
    p.volume("freight_floor", "job", spot(mid(i) - 0.65, 10.15, 1.2), (3.2, 2.6, 3.2))
    p.spawn("crate_freight", spot(mid(i) - 0.65, 10.15), 90)
    p.spawn("npc_freight", spot(mid(i) - 0.6, 13.75), 90)
    p.spawn("crates_beside", spot(mid(i) + 1.95, 10.2), 90)


def plan():
    """A plan of the Ring, 2.6 by 1.7 m, on a wall at z = 0 and read from +Z. Origin in its middle."""
    m = Mesh()
    m.box("white_panel", (2.6, 1.7, 0.03), (0, 0, 0.015), bevel=0.008)
    q = lambda x, y, d=0.0315: np.array([x, y, d])
    m.text("black", "Corrin Ring", 0.16, q(-1.2, 0.63), I3, 0.0, align="l")
    c = q(-0.35, -0.1)
    m.lathe("teal", [(0.62, 0), (0.5, 0)], c, rx(90), seg=64)
    m.lathe("teal", [(0.09, 0), (0, 0)], c, rx(90), seg=32)
    for k in range(6):
        m.box("teal", (0.42, 0.028, 0.001), c + rz(60 * k) @ np.array([0.295, 0, 0]), rz(60 * k), bevel=0)
    m.cyl("sign_amber", 0.055, 0.002, c + rz(-30) @ np.array([0.56, 0, 0]), rx(90), seg=24)
    for k, (t, s) in enumerate((("You are here", "Arrivals, on the rim"), ("Hangars 1 to 26", "By lift, to your own door"), ("Docks A to F", "Straight on"), ("The Long Table", "Follow the smell of bread"))):
        m.text("black", t, 0.085, q(0.45, 0.35 - 0.29 * k), I3, 0.0, align="l")
        m.text("steel_dark", s, 0.052, q(0.45, 0.26 - 0.29 * k), I3, 0.0, align="l")
    return m


def ships(p, i):
    """The ship seller, open to the hall beside the lifts: a counter, models of what is for sale, and a plan of the Ring."""
    s = mid(i)
    m = Mesh()
    h = GY - 0.4
    cc.along(m, "teal", (0.02, h, 5.76), (BACK - 0.01, h / 2, 0), skip="+x-y+y-z+z", color=1.5)
    cc.along(m, "timber_pale", (0.05, 0.9, 5.76), (BACK - 0.03, 0.45, 0))
    m.box("black", (0.2, 0.86, 5.0), (SX - 0.02, GY - 0.83, 0), bevel=0.012)
    m.text("sign_amber", "Ring Ships", 0.4, (SX - 0.122, GY - 1.0, 0), OUT, 0.012, track=0.03)
    m.collide((0.2, 0.9, 5.0), (SX, GY - 0.85, 0))
    m.merge(plan(), (10.6, 1.75, -2.9), I3)
    counter(m, 12.4, -1.4, 1.4, front="timber")
    till(m, 12.4, -1.05)
    for k in range(3):  # papers for buyers
        m.box("paper", (0.21, 0.004, 0.148), (12.32, 0.982 + 0.004 * k, 0.75), ry(4 * k - 5), bevel=0)
    m.text("black", "What fits your hangar", 0.017, (12.32, 0.9925, 0.75), OUT @ rx(-90), 0.0)
    for y in (1.35, 2.15):  # shelves for the models
        m.box("timber_pale", (0.5, 0.035, 5.0), (BACK - 0.27, y, 0), bevel=0.006)
        for z in (-2.2, 0, 2.2):
            m.box("steel_dark", (0.4, 0.05, 0.03), (BACK - 0.22, y - 0.04, z), bevel=0.003)
    for y, names in zip((1.35, 2.15), FLEET):
        for k, (name, _, metres, _) in enumerate(names):
            z = -1.6 + 1.6 * k
            m.box("steel_dark", (0.012, 0.075, 0.6), (BACK - 0.515, y - 0.058, z), bevel=0.002)
            m.text("sign_ink", f"{name}  {metres} m", 0.05, (BACK - 0.5225, y - 0.075, z), OUT, 0.0)
    bay(p, "sales", m, i, far=60, shadow=False)
    put(p, "cc_fleet", s, BACK - 0.27, yaw=-90)
    put(p, "cc_ship_plinth", s + 1.75, 9.9, yaw=20)
    lamp(p, s, 11.0, 3.4, "#F2F5FF", 2.4, 6.5, far=70)
    point(p, "term_ships", "terminal", s, 11.5, 1.8, "Ships for sale")
    p.spawn("npc_ships", spot(s, 13.35), 90)


def jobs(p, i):
    """The hiring wall: two job screens under a board that says so."""
    s = mid(i)
    m = Mesh()
    m.box("black", (0.2, 0.86, 5.0), (SX - 0.02, GY - 0.83, 0), bevel=0.012)
    m.text("sign_amber", "Work", 0.4, (SX - 0.122, GY - 1.0, 0), OUT, 0.012, track=0.03)
    m.collide((0.2, 0.9, 5.0), (SX, GY - 0.85, 0))
    m.box("timber", (0.06, 2.3, 5.3), (13.2, 1.45, 0), bevel=0.008)
    cc.along(m, "white_panel", (0.2, GY - 0.4, 5.7), (13.33, (GY - 0.4) / 2, 0))
    cc.along(m, "steel_clean", (0.012, 0.12, 5.7), (13.224, 0.06, 0))
    for z in (-1.9, 1.9):
        m.collide((0.3, GY - 0.4, 1.9), (13.33, (GY - 0.4) / 2, z))
    m.collide((0.3, GY - 0.4, 1.9), (13.33, (GY - 0.4) / 2, 0))
    for k, (sheet, x, y) in enumerate((("c_hire", 9.6, 1.62), ("c_dock", 10.15, 1.58), ("c_insure", 10.7, 1.65), ("c_table", 11.4, 1.6), ("c_stone", 12.2, 1.6))):
        m.printed("corrin", sheet, at=(x, y, -2.888), rot=rz((1.2, -0.8, 0.5, -1.5, 0.7)[k]))
    m.box("timber_dark", (3.4, 0.86, 0.012), (10.9, 1.62, -2.895), bevel=0.002)
    m.text("sign_ink", "Pick one. Do it well. Come back.", 0.13, (13.165, 2.3, 0), OUT, 0.0)
    bay(p, "work_wall", m, i)
    for n, z in ((1, -1.3), (2, 1.3)):
        put(p, "pr_terminal", s + z, 12.95, yaw=-90)
        point(p, f"term_jobs_{n}", "terminal", s + z, 12.05, 1.5, "Jobs")
    lamp(p, s, 10.6, 3.4, "#FFF0DC", 2.4, 6.5, far=70)
    for z in (-1.9, 1.9):
        put(p, "cc_rail_seat", s + z, 9.7)


def lift_wall():
    """The wall of one bay with two lift doors in it, their signs and buttons."""
    X = 11.6
    m = Mesh()
    zs = (-1.5, 1.5)
    edges = [-3.0, *[z + d for z in zs for d in (-cc.DOOR_W / 2, cc.DOOR_W / 2)], 3.0]
    for a, b in ((edges[0], edges[1]), (edges[2], edges[3]), (edges[4], edges[5])):
        m.box("white_panel", (0.12, GY - 0.4, b - a), (X + 0.06, (GY - 0.4) / 2, (a + b) / 2), bevel=0)
        m.box("steel_clean", (0.012, 0.12, b - a), (X - 0.006, 0.06, (a + b) / 2), bevel=0)
        m.collide((0.12, GY - 0.4, b - a), (X + 0.06, (GY - 0.4) / 2, (a + b) / 2))
    for k, z in enumerate(zs):
        h = GY - 0.4 - cc.DOOR_H
        m.box("white_panel", (0.12, h, cc.DOOR_W), (X + 0.06, cc.DOOR_H + h / 2, z), bevel=0)
        m.collide((0.12, h, cc.DOOR_W), (X + 0.06, cc.DOOR_H + h / 2, z))
        for s in (-1, 1):
            m.box("steel_clean", (0.17, cc.DOOR_H + 0.05, 0.08), (X + 0.045, (cc.DOOR_H + 0.05) / 2, z + s * (cc.DOOR_W / 2 + 0.02)), bevel=0.006)
        m.box("steel_clean", (0.17, 0.08, cc.DOOR_W + 0.12), (X + 0.045, cc.DOOR_H + 0.03, z), bevel=0.006)
        m.box("black", (0.08, 0.5, 2.0), (X - 0.04, 2.72, z), bevel=0.01)
        m.box("sign_amber", (0.004, 0.36, 0.36), (X - 0.082, 2.72, z - 0.74), bevel=0)
        cc.arrow(m, "black", 0.24, (X - 0.0855, 2.72, z - 0.74), OUT, 0)
        m.text("sign_ink", "Hangars", 0.17, (X - 0.0815, 2.635, z - 0.46), OUT, 0.0, align="l")
        m.box("steel_clean", (0.012, 0.2, 0.1), (X - 0.006, 1.2, z + cc.DOOR_W / 2 + 0.28), bevel=0.003)
        m.cyl("lamp_green", 0.022, 0.006, (X - 0.012, 1.22, z + cc.DOOR_W / 2 + 0.28), OUT @ rx(90), seg=16, color=0.35)
    m.box("black", (0.2, 0.86, 5.0), (SX - 0.02, GY - 0.83, 0), bevel=0.012)
    m.text("sign_ink", "Lifts to your hangar", 0.34, (SX - 0.122, GY - 0.97, 0), OUT, 0.012, track=0.03)
    m.collide((0.2, 0.9, 5.0), (SX, GY - 0.85, 0))
    return curve(m)


def lifts(p):
    """Four lifts in the middle of the hall. Any of them takes each rider to their own hangar, so their signs give no number."""
    X = 11.6
    xs = X + 0.15 + cc.CAR_D / 2
    for i in (7, 8):
        put(p, "ch_lift_wall", mid(i))
        zs = (-1.5, 1.5)
        for k, z in enumerate(zs):
            n = 1 + k + 2 * (i - 7)
            at, rot = stand(mid(i) + z, xs)
            cc.add_ride(p, str(n), at, rot @ OUT, -90, "TO YOUR HANGAR", "Go up to your hangar")
        lamp(p, mid(i), 9.9, 3.4, "#F2F5FF", 2.4, 6.5, far=70)


def long_table(p):
    """The Long Table: open to the hall over four bays. One table, sixty seats, a kitchen along the back wall."""
    middle = (CAFE[0] + CAFE[1]) / 2
    X = 10.35
    g = np.random.default_rng(12)
    for k, i in enumerate((10, 11, 12, 13)):
        put(p, "cc_floor_boards", mid(i))
        m = Mesh()
        m.box("timber_dark", (0.2, 0.86, 5.0), (SX - 0.02, GY - 0.83, 0), bevel=0.012)
        m.collide((0.2, 0.9, 5.0), (SX, GY - 0.85, 0))
        words = ("The Long Table", "One table", "Sixty seats", "The Long Table")[k]
        m.text("sign_amber" if k in (0, 3) else "sign_ink", words, 0.36, (SX - 0.122, GY - 0.98, 0), OUT, 0.012, font=SERIF, track=0.02)
        # the kitchen: counter, back shelf, tiles
        m.box("tile_white", (0.03, 1.5, 5.98), (BACK - 0.015, 1.7, 0), bevel=0, skip="+x-z+z")
        counter(m, 13.0, -3.0 + (0.9 if k == 0 else 0), 3.0 - (0.9 if k == 3 else 0), top="timber_pale", front="tile_white")
        cc.along(m, "steel_satin", (0.6, 0.9, 5.7), (BACK - 0.32, 0.45, 0))
        m.box("steel_clean", (0.64, 0.03, 5.8), (BACK - 0.33, 0.915, 0), bevel=0.006)
        for z in (-1.9, 0, 1.9):
            m.collide((0.66, 0.93, 1.94), (BACK - 0.33, 0.465, z))
        for z in np.linspace(-2.5, 2.5, 6):
            m.box("steel_dark", (0.004, 0.7, 0.01), (BACK - 0.6225, 0.45, z), bevel=0)
            m.box("steel_clean", (0.014, 0.014, 0.4), (BACK - 0.63, 0.74, z - 0.45), bevel=0.003) if z > -2.4 else None
        for y in (1.75, 2.2):
            m.box("timber", (0.3, 0.035, 5.4), (BACK - 0.18, y, 0), bevel=0.006)
            for z in (-2.3, 0, 2.3):
                m.box("steel_dark", (0.26, 0.03, 0.03), (BACK - 0.17, y - 0.03, z), bevel=0)
            gd.row(m, -2.6, 2.6, y + 0.018, 0.0, g, []) if False else None
            z = -2.55
            while z < 2.45:
                name = ("jar", "plates", "bowls", "caddy", "bottle", "teapot", "cup", "tin")[int(g.integers(8))]
                w = gd.ITEMS[name][0]
                gd.place(m, name, (BACK - 0.17, y + 0.018, z + w / 2), -90, gd.ITEMS[name][1][int(g.integers(len(gd.ITEMS[name][1])))])
                z += w + 0.05
        for name, x, y, z in (("pot", BACK - 0.33, 0.93, -1.9), ("kettle", BACK - 0.33, 0.93, -1.3), ("pot", BACK - 0.33, 0.93, 0.6), ("loaf", 13.0, 0.98, -1.7), ("loaf", 13.0, 0.98, -1.35),
                              ("bun", 13.0, 0.98, 0.3), ("bun", 13.05, 0.98, 0.45), ("teapot", 12.95, 0.98, 1.5), ("bowls", 13.0, 0.98, 1.95)):
            gd.place(m, name, (x, y, z), -90)
        till(m, 13.0, -0.5) if k in (1, 2) else None
        bay(p, f"kitchen_{k + 1}", m, i, far=70)
        lamp(p, mid(i), 12.6, 3.3, "#FFDFB4", 2.0, 6.0, far=70)
        for z in (-2.25, -0.75, 0.75, 2.25):
            if abs(mid(i) + z - middle) < 9:
                put(p, "cc_pendant", mid(i) + z, X, GY - 0.4, solid=False)
    m = Mesh()   # the menu, over the kitchen in the middle, both sides of the bay's edge
    m.box("black", (0.05, 0.95, 3.4), (12.55, 3.2, 0), bevel=0.01)
    m.text("sign_amber", "TODAY", 0.13, (12.522, 3.48, -1.58), OUT, 0.0, align="l")
    for k, (a, b) in enumerate((("Vegetable stew, bread", "8"), ("Fried rice, egg", "7"), ("Noodles in broth", "6"), ("Two eggs, anything", "5"), ("Tea, all you can hold", "1"), ("Yesterday's cake", "2"))):
        z, y = (-1.58, 0.05) if k < 3 else (0.12, 1.55)
        yy = 3.29 - 0.15 * (k % 3) - 0.02
        m.text("sign_ink", a, 0.085, (12.522, yy, -1.58 if k < 3 else 0.12), OUT, 0.0, align="l")
        m.text("sign_amber", b, 0.085, (12.522, yy, -0.08 if k < 3 else 1.58), OUT, 0.0, align="r")
    for z in (-1.4, 1.4):
        m.rod("steel_dark", (12.55, 3.66, z), (12.55, GY - 0.4, z), 0.012, seg=6)
    at, rot = stand(middle)
    p.own_mesh("menu", Mesh().merge(curve(m), at, rot), far=50, shadow=False)
    for k in (-1, 0, 1):
        put(p, "cc_long_table", middle + 6 * k, X)
    things = Mesh()
    for k in range(30):
        s = middle - 9 + 0.3 + 0.6 * k
        for side in (-1, 1):
            off = 0.12 * (g.random() - 0.5) + (0.1 if g.random() < 0.3 else 0)
            put(p, "cc_stool", s + 0.05 * (g.random() - 0.5), X + side * (0.86 + off), yaw=360 * g.random())
            q = Mesh()
            cc.place_setting(q, 0, side, g)
            add(things, q, s, X)
        if k % 5 == 2:
            q = Mesh()
            gd.place(q, "jar", (0, 0.761, 0), 90 * k)
            gd.place(q, "bottle", (0.02, 0.761, 0.13), 90)
            add(things, q, s, X)
        if k in (6, 21):
            q = Mesh()
            pp.bowl_of_fruit(q, (0, 0.761, 0), 0)
            add(things, q, s, X)
    p.own_mesh("on_the_table", things, far=26, shadow=False)
    for s in (middle - 6, middle, middle + 6):
        lamp(p, s, X, 2.3, "#FFC98A", 1.7, 5.0, far=60)
    # Benno's coat, on a hook at the end of the counter
    m = Mesh()
    m.box("timber", (0.7, 0.09, 0.02), (11.4, 1.72, 0.12), bevel=0.004)
    for x in (11.2, 11.4, 11.6):
        m.tube("steel_clean", [(x, 1.7, 0.13), (x, 1.69, 0.18), (x, 1.72, 0.2)], 0.006, 6)
    m.merge(garment("m", "#E8E4DA", "coverall", 1), (11.4, 1.71, 0.24), ry(180))
    at, rot = stand(CAFE[0])
    p.own_mesh("cook_coat", Mesh().merge(curve(m), at, rot), far=40, shadow=False)
    p.spawn("coat_hook", spot(CAFE[0] + 0.9, 11.4), 0)
    p.spawn("npc_benno", spot(middle, 13.75), 90)
    p.spawn("long_table", spot(middle, 8.9), -90)


def signs(p):
    """Black signs over the way through. Names of places are straight on; the lifts and the table are at the side of the shops."""
    top = 9.4
    docks, customs, lifts = [("arrow", 0), ("words", "Docks A to F"), None], [("badge", "C"), ("words", "Customs")], ("words", "Lifts to hangars")
    from_plus = [*docks, *customs, None, lifts, ("arrow", -90)]
    from_minus = [("arrow", 90), lifts, None, ("badge", "L"), ("words", "The Long Table"), None, ("arrow", 0)]
    for k, s in enumerate((20.0, -16.0)):
        m = Mesh()
        a = from_plus if k == 0 else [*docks, *customs]
        b = [("arrow", 0), ("words", "Ring road"), None, ("amber", "Way out")] if k == 0 else from_minus
        cc.hanging(m, 5.6, 0.62, (a, b), 4.7)
        q = Mesh()
        add(q, m, s, 1.2, top - 0.02)
        p.own_mesh(f"sign_{k + 1}", q, solid=False, shadow=False)
    m, q = Mesh(), Mesh()
    cc.hanging(m, 3.2, 0.5, ([("words", "Lodgings"), ("amber", "Up the stair"), ("arrow", -90)], [("arrow", 90), ("words", "Lodgings"), ("amber", "Up the stair")]), 4.9)
    add(q, m, 40.5, 4.0, top - 0.02)
    p.own_mesh("sign_lodgings", q, solid=False, shadow=False)
    for s, yaw in ((23.0, 0), (22.8, 180), (-24.0, 0), (-24.2, 180)):
        put(p, "cc_arrivals", s, -3.6, 8.3, yaw=yaw, solid=False)


def seats(p):
    g = np.random.default_rng(9)
    for i in range(16):
        s = mid(i)
        if i in (0, 15):
            continue
        if i % 2:
            put(p, f"cc_planter_{'abc'[(i // 2) % 3]}", s, -7.85, yaw=180 * (i // 2 % 2))
        elif i != SALON:
            for z in (-1.45, 1.45):
                put(p, "cc_seats", s + z, -8.0, yaw=90)
    for s in (-27, 3, 27):
        put(p, "cc_bin", s + 3.1, -7.6, yaw=90)
    for s, x, c, a in ((-39.6, -7.2, "red", 20), (-16.4, -7.0, "blue", -30), (-4.6, -7.1, "grey", 80), (9.4, -7.2, "red", 100), (9.9, -7.25, "blue", 65), (32.8, -7.1, "grey", 10), (-11.2, 11.7, "red", -70), (-13.9, 11.6, "blue", -110)):
        put(p, f"cc_case_{c}", s, x, yaw=a)
    # upstairs: places to sit and look down, and a table or two
    for s in (-33, -21, -9, 9, 21, 33):
        put(p, "cc_rail_seat", s, 8.3, GY)
        if 11 < s + 4.2 < 36:
            continue  # the lodgings
        put(p, "cc_table", s + 4.2, 12.2, GY)
        for a in (0, 120, 240):
            q = np.array([math.sin(math.radians(a)), math.cos(math.radians(a))]) * 0.68
            put(p, "cc_chair", s + 4.2 + q[1], 12.2 + q[0], GY, yaw=a + 180)
    for s in (-27, -3, 10.2, 42):
        put(p, f"cc_planter_{'cab'[int(s) % 3]}", s, 13.6, GY)


SALON = 4  # the bay whose windows the stylist stands before, across from the market


def stylist(p):
    """An open stand by the windows: two chairs at their mirrors, a desk to ask at, and room to walk round both chairs."""
    s = mid(SALON)
    m = Mesh()
    along = cc.along(Mesh(), "timber_pale", (3.5, 0.012, 4.9), (-7.35, 0.006, 0), color=0.3)
    m.merge(along)
    for z in (-2.44, 2.44):  # an edge of steel round the boards
        m.box("steel_bright", (3.5, 0.014, 0.03), (-7.35, 0.007, z), bevel=0)
    # the wall that carries the mirrors, with its back to the windows
    m.box("teal", (0.12, 2.3, 4.3), (-9.1, 1.15, 0), bevel=0.012, color=1.3)
    m.box("timber_pale", (0.16, 0.05, 4.36), (-9.1, 2.32, 0), bevel=0.01)
    m.collide((0.14, 2.35, 4.3), (-9.1, 1.17, 0))
    m.box("teal", (0.16, 0.5, 4.3), (-9.1, 2.68, 0), bevel=0.012, color=0.25)
    m.text("screen_ink", "Comb & Mirror", 0.3, (-9.015, 2.57, 0), IN, 0.008, track=0.03)
    m.text("screen_ink", "Comb & Mirror", 0.3, (-9.185, 2.57, 0), OUT, 0.008, track=0.03)
    for k, z in enumerate((-1.25, 0.75)):
        salon.station(m, (-9.04, 0, z), IN, w=1.5, seed=k)
        salon.chair(m, (-7.75, 0, z), OUT)
    salon.desk(m, (-6.1, 0, 1.95), IN)
    bay(p, "stylist", m, SALON, far=90)
    for z in (-1.25, 0.75):
        lamp(p, s + z, -7.9, 2.9, "#FFE9D0", 1.3, 3.2, far=40)
    point(p, "term_stylist", "terminal", s + 1.95, -5.2, 1.5, "Stylist")
    p.spawn("npc_stylist", spot(s + 1.95, -6.75), -90)
    p.view("stylist", spot(s + 2.6, -2.6, 1.75), spot(s - 0.3, -8.6, 1.2), 70)


def statue():
    """Aurel Corrin, who is said to have finished the Ring. He looks along the hall at whoever has just come in."""
    m = Mesh()
    m.box("terrazzo_hall", (2.6, 0.18, 2.6), (0, 0.09, 0), bevel=0.02, color=0.42)
    m.box("terrazzo_hall", (2.2, 0.18, 2.2), (0, 0.27, 0), bevel=0.02, color=0.42)
    m.box("terrazzo_hall", (1.3, 1.1, 1.3), (0, 0.91, 0), bevel=0.02, color=0.55)
    m.box("terrazzo_hall", (1.42, 0.08, 1.42), (0, 1.5, 0), bevel=0.02, color=0.42)
    m.merge(cc.figure(), (0, 1.56, 0), ry(180), 1.55)
    for q in (I3, ry(180)):
        f = q @ np.array([0, 0, 0.6525])
        m.box("bronze", (0.9, 0.5, 0.01), f + [0, 0.98, 0], q, bevel=0.003, color="#5E4630")
        f = q @ np.array([0, 0, 0.6585])
        m.text("bronze", "AUREL CORRIN", 0.1, f + [0, 1.04, 0], q, 0.003, font=SERIF, color="#E8CF9A")
        m.text("bronze", "Steward. He finished the Ring.", 0.045, f + [0, 0.92, 0], q, 0.003, font=SERIF, color="#E8CF9A")
        m.text("bronze", "Year 33", 0.045, f + [0, 0.83, 0], q, 0.003, font=SERIF, color="#E8CF9A")
    m.collide((2.6, 0.18, 2.6), (0, 0.09, 0)).collide((2.2, 0.18, 2.2), (0, 0.27, 0)).collide((1.3, 1.3, 1.3), (0, 0.9, 0)).collide((0.9, 2.9, 0.7), (0, 2.9, 0))
    return m


CALLS = ((-9.0, 2.7), (9.0, 2.7))  # where the ship desks stand, each with two desks a side


def ship_desk():
    """An island with two desks a side. Origin on the floor in its middle; its desks face -X and +X."""
    m = Mesh()
    long = 3.9
    m.box("steel_dark", (0.5, 0.1, long - 0.1), (0, 0.05, 0), bevel=0)
    m.box("white_panel", (0.62, 0.86, long), (0, 0.53, 0), bevel=0.02)
    m.box("timber_pale", (1.02, 0.045, long + 0.06), (0, 0.985, 0), bevel=0.012)
    m.box("steel_dark", (0.1, 1.34, long - 0.5), (0, 1.67, 0), bevel=0.008)
    m.box("black", (0.16, 0.44, long), (0, 2.55, 0), bevel=0.012)
    for side, rot in ((-1, OUT), (1, IN)):
        at = lambda y, z, d: np.array([side * d, y, -side * z])
        m.text("sign_amber", "Call your ship", 0.22, at(2.5, 0, 0.082), rot, 0.0)
        m.text("sign_ink", "Then take any lift", 0.085, at(2.375, 0, 0.082), rot, 0.0)
        for n, z in enumerate((-1.0, 1.0)):
            q = rot @ rx(-12)
            c = at(1.52, z, 0.2)
            m.box("steel_dark", (0.06, 0.3, 0.06), at(1.48, z, 0.1), bevel=0.004)
            m.box("steel_dark", (1.1, 0.68, 0.04), c, q, bevel=0.01)
            m.box("screen_page", (1.04, 0.62, 0.002), c + q @ np.array([0, 0, 0.0212]), q, bevel=0)
            on = lambda x, y: c + q @ np.array([x, y, 0.0228])
            m.text("screen_ink", "YOUR SHIPS", 0.05, on(-0.46, 0.2), q, 0.0, align="l")
            m.text("screen_mark", "PICK ONE", 0.032, on(0.46, 0.2), q, 0.0, align="r")
            for j, (size, take) in enumerate((("Small bays", "9 to 24"), ("Medium bays", "1 to 8"), ("Large bays", "25, 26"))):
                m.box("screen_mark", (0.94, 0.003, 0.0004), on(0, 0.13 - 0.14 * j), q, bevel=0)
                m.text("screen_ink", size, 0.042, on(-0.46, 0.045 - 0.14 * j), q, 0.0, align="l")
                m.text("screen_ink", take, 0.042, on(0.46, 0.045 - 0.14 * j), q, 0.0, align="r")
            m.box("rubber", (0.2, 0.008, 0.3), at(1.011, z, 0.36), bevel=0.003)
    m.collide((1.02, 1.0, long + 0.06), (0, 0.5, 0)).collide((0.4, 1.8, long), (0, 1.9, 0))
    return m


def calls(p):
    """Where you call your ship: two islands on the way to the lifts, with room to queue on both sides of each."""
    for k, (s0, x0) in enumerate(CALLS):
        put(p, "ch_ship_desk", s0, x0)
        for n, (side, z) in enumerate(((-1, -1.0), (-1, 1.0), (1, -1.0), (1, 1.0))):
            point(p, f"term_call_{1 + n + 4 * k}", "terminal", s0 + z, x0 + side * 1.05, 1.3, "Call your ship")


def customs(p):
    """Two desks across the way to the docks, with belts to queue between."""
    s0 = -36.0
    for k, x in enumerate((-2.9, 2.1)):
        m = Mesh()
        m.box("white_panel", (1.0, 1.02, 2.2), (0, 0.55, 0), bevel=0.02)
        m.box("steel_dark", (0.9, 0.06, 2.1), (0, 0.03, 0), bevel=0)
        m.box("timber_pale", (1.1, 0.05, 2.3), (0, 1.085, 0), bevel=0.012)
        m.box("glass_hall", (0.016, 0.7, 2.2), (0.46, 1.46, 0), bevel=0, skip="-y")
        m.box("sign_amber", (0.012, 0.34, 0.34), (-0.507, 0.62, -0.7), bevel=0)
        m.box("sign_amber", (0.012, 0.34, 0.34), (0.507, 0.62, 0.7), bevel=0)
        m.text("black", "C", 0.22, (-0.5145, 0.51, -0.7), OUT, 0.0)
        m.text("black", "C", 0.22, (0.5145, 0.51, 0.7), IN, 0.0)
        m.text("black", "Customs", 0.17, (-0.502, 0.56, 0.05), OUT, 0.0)
        m.text("black", "Customs", 0.17, (0.502, 0.56, -0.05), IN, 0.0)
        r = ry(90) @ rx(-20)
        m.box("steel_dark", (0.44, 0.3, 0.03), (-0.2, 1.36, 0.5), ry(-90) @ ry(180) @ rx(-10), bevel=0.006)
        m.box("steel_dark", (0.06, 0.2, 0.06), (-0.22, 1.2, 0.5), bevel=0.004)
        pp.clipboard(m, (-0.1, 1.11, -0.5), 80, "deliveries")
        m.collide((1.1, 1.8, 2.3), (0, 0.9, 0))
        q = Mesh()
        add(q, m, s0, x)
        p.own_mesh(f"customs_{k + 1}", q)
    for x in (-1.2, 4.0):
        for n in range(3):
            put(p, "cc_queue", s0 + 1.6 + 2.0 * n, x, yaw=-90)
    p.spawn("npc_customs", spot(s0, -1.9), 90)


def lamps(p):
    """The strips light the hall. Four lamps in its length may cast shadows; the rest are for the light between them."""
    for i in range(16):
        s = mid(i)
        if i % 2 == 0:
            lamp(p, s + 3, 0.5, 8.2, "#F4F6FF", 9.0, 13.5, spot=70, aim=(0, -1, 0), shadow=i % 4 == 0, far=110)
        else:
            lamp(p, s + 3 if i < 15 else s, -6.8, 6.0, "#F4F6FF", 3.0, 10.0, far=90)
    for s in (-39, -21, -3, 15, 33):
        lamp(p, s, 11.5, 7.0, "#F4F6FF", 2.4, 9.5, far=80)
    for k in (-1, 0, 1):
        at = spot(32 * k, (WL + WR) / 2, 4.4)
        p.probe(at, (WR - WL + 0.4, 13.5 if k else 11.0, 32.0), "#D6D8DA", 0.95)


class Ground:
    """Where people can stand and walk: a grid of 0.25 m over a floor of the hall, clear of everything solid by 0.4 m."""
    CELL = 0.25

    def __init__(self, p, y=0.0):
        self.y = y
        self.s, self.x = np.arange(-47.25, 47.3, self.CELL), np.arange(WL + 0.5, WR - 0.4, self.CELL)
        S, X = (a.ravel() for a in np.meshgrid(self.s, self.x, indexing="ij"))
        a = S / cc.R
        up = np.column_stack([0 * a, np.cos(a), -np.sin(a)])
        feet = np.column_stack([X, cc.R - (cc.R - y) * np.cos(a), (cc.R - y) * np.sin(a)])
        free, floor = np.ones(len(S), bool), np.zeros(len(S), bool)
        for c, half, rot, _ in p.colliders:
            near = np.flatnonzero((np.abs(feet + up - c) < np.abs(rot) @ np.asarray(half) + 1.6).all(1))
            if not len(near):
                continue
            for h in (0.12, 0.5, 1.0, 1.4, 1.7):
                free[near] &= ~(np.abs((feet[near] + up[near] * h - c) @ rot) < np.asarray(half) + (0.4, 0.0, 0.4)).all(1)
            floor[near] |= (np.abs((feet[near] - up[near] * 0.05 - c) @ rot) < half).all(1)
        self.free = (free & floor).reshape(len(self.s), len(self.x))

    def near(self, s, x):
        """The free cell nearest to a spot."""
        i, j = np.nonzero(self.free)
        k = np.argmin((self.s[i] - s) ** 2 + (self.x[j] - x) ** 2)
        return int(i[k]), int(j[k])

    def sees(self, a, b):
        n = 2 + 4 * max(abs(a[0] - b[0]), abs(a[1] - b[1]))
        i, j = (np.round(np.linspace(a[k], b[k], n)).astype(int) for k in (0, 1))
        return self.free[i, j].all()

    def way(self, a, b):
        """A walk from spot a to spot b round whatever is between them: [(s, x)], with corners at most 4 m apart."""
        a, b = self.near(*a), self.near(*b)
        came, edge = {a: None}, [(0.0, a)]
        cost = {a: 0.0}
        while edge:
            _, c = heapq.heappop(edge)
            if c == b:
                break
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                n = (c[0] + di, c[1] + dj)
                if 0 <= n[0] < len(self.s) and 0 <= n[1] < len(self.x) and self.free[n]:
                    g = cost[c] + math.hypot(di, dj)
                    if g < cost.get(n, 1e9):
                        cost[n], came[n] = g, c
                        heapq.heappush(edge, (g + math.hypot(n[0] - b[0], n[1] - b[1]), n))
        path = [b]
        while came[path[-1]] is not None:
            path.append(came[path[-1]])
        path.reverse()
        out, k = [path[0]], 0
        while k < len(path) - 1:  # cut corners wherever the straight line is clear
            k = max(q for q in range(k + 1, len(path)) if q == k + 1 or self.sees(path[k], path[q]))
            out.append(path[k])
        spots = [(self.s[i], self.x[j]) for i, j in out]
        full = [spots[0]]
        for (s0, x0), (s1, x1) in zip(spots, spots[1:]):
            n = max(1, math.ceil(math.hypot(s1 - s0, x1 - x0) / 4))
            full += [(s0 + (s1 - s0) * u / n, x0 + (x1 - x0) * u / n) for u in range(1, n + 1)]
        return full


def people(p):
    """Travellers, hands off shift and staff. Drawn by client/places/residents.gd, which knows the floor is round."""
    g = np.random.default_rng(77)
    dyes = ("#4C5A66", "#8C6A3E", "#5F6B4A", "#7A3B2C", "#3C4650", "#B08A4A", "#6B6F72", "#39505C", "#C9CDD0", "#8FA6B8", "#A5682E", "#54465A")
    who = lambda k: dict(body=("m", "f", "m2", "f2")[int(g.integers(4))], dye=dyes[int(g.integers(len(dyes)))], wear="dray" if g.random() < 0.18 else "work", speed=float(g.uniform(1.05, 1.45)))
    ground, above = Ground(p), Ground(p, GY)

    def stop(s, x, t, yaw, on=ground):
        i, j = on.near(s, x)
        return (*spot(on.s[i], on.x[j], on.y), t, yaw)

    def walk(*marks, **k):
        """marks: (s, x, seconds, yaw). They find their own way from one to the next."""
        out = [stop(*marks[0])]
        for a, b in zip(marks, marks[1:]):
            out += [(*spot(s, x), 0, 0) for s, x in ground.way(a[:2], b[:2])[1:-1]] + [stop(*b)]
        p.resident(*out, **{**who(0), **k})
    # staff
    for name, s, x in (("outfitter", mid(2) - 1.4, 13.6), ("gunsmith", mid(3) - 0.6, 13.4), ("market", mid(4) - 0.9, 13.5), ("freight", mid(5) - 0.6, 13.75), ("ships", mid(6), 13.35)):
        p.resident(stop(s, x, 60, 90), **who(0))
    walk((mid(11), 13.9, 24, 90), (mid(12), 13.9, 16, 90), (mid(12) + 2, 13.9, 9, -90), body="f", dye="#E8E4DA", wear="work")
    p.resident((*spot(mid(SALON) - 0.25, -7.7), 24, 180), (*spot(mid(SALON) - 0.25, -6.7), 0, 0), (*spot(mid(SALON) + 1.95, -6.75), 20, -90), body="f2", dye="#54465A", speed=0.8)  # the stylist
    for x in (-1.95, 3.05):
        p.resident(stop(-36.0, x, 60, 90 if x < 0 else 90), **who(0))
    # through the hall, both ways
    for k in range(14):
        x = float(g.uniform(-4.6, 4.8))
        a, b = float(g.uniform(-45, -39)), float(g.uniform(24, 46))
        x = x if abs(x + 1.6) > 1.9 else x + 3.9
        if g.random() < 0.5:
            a, b = b, a
        walk((a, x, float(g.uniform(6, 20)), float(g.uniform(0, 360))), (b, x, float(g.uniform(6, 20)), float(g.uniform(0, 360))))
    # from the lifts to the shops, the table and the seats
    for s0, x0, s1, x1, yaw in ((-4.5, 10.4, mid(2) - 1.2, 11.5, -90), (-1.5, 10.4, mid(4) - 1.0, 11.4, -90), (1.5, 10.4, mid(9) - 1.3, 11.9, -90), (4.5, 10.4, mid(10), 8.7, -90)):
        walk((s0, x0, 12, 90), (s1, x1, 25, yaw))
    # standing about
    for s, x, yaw in ((8.6, -4.9, 200), (9.5, -4.6, 60), (9.3, -5.6, 320), (-18.0, 3.4, 90), (-18.9, 3.9, 300), (30.5, 4.8, 40), (31.3, 4.6, 230), (19.0, -4.2, 5), (-24.6, -4.4, 180), (2.5, -3.2, 120),
                      (-30.6, -0.3, 0), (-32.2, -0.35, 0), (-31.0, 4.9, 0), (mid(5) - 0.6, 11.3, -90)):
        p.resident(stop(s, x, 60, yaw), **who(0))
    # at the table, on the far side of the benches, waiting to be served
    for s in (mid(10) + 1.0, mid(11) + 1.9, mid(12) + 0.4, mid(13) - 0.7):
        p.resident(stop(s, 12.2, 60, -90), **who(0))
    # up on the gallery, looking down
    for s in (-29, -14, 2, 17, 29):
        p.resident(stop(s, 6.95, 60, 90, above), **who(0))


def fill(p):
    from . import corrin_lodgings
    for name, one in (("ch_ship_desk", ship_desk), ("ch_lift_wall", lift_wall), ("ch_statue", statue)):
        if name not in corrin_lodgings.KIT.pieces:
            corrin_lodgings.KIT.add(name, one())
    outfitter(p, 2)
    gunsmith(p, 3)
    market(p, 4)
    freight(p, 5)
    ships(p, 6)
    lifts(p)
    jobs(p, 9)
    long_table(p)
    for s in [mid(i) - 3 for i in (2, 3, 4, 5, 6, 7, 9, 10, 14)]:
        put(p, "cc_party", s)
    signs(p)
    seats(p)
    stylist(p)
    put(p, "ch_statue", 0.0, -1.6)
    customs(p)
    calls(p)
    corrin_lodgings.build(p)
    lamps(p)
    people(p)
    p.spawn("arrive", spot(0.0, 9.6), -90)  # facing the lifts, with the pillar behind
    p.spawn("hall", spot(12.0, 2.0), 0)
