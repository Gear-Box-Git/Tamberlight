"""Gun parts (GUN-005). Each part's origin is the mount it goes on; see PARTS below for how each place works.

Sights sit up from the rail (+Z). Muzzles, barrels and shrouds run forward (+Y) from the origin on the bore line.
Front grips hang down (-Z). Lights sit out along +Z and the game turns them to the side the gun wants.
Stocks run back (-Y). Handles are built round the middle of the hand.

Barrels and shrouds must suit guns of any length, so they come in pieces the game lays out:
  barrel:  `root` stays put, `tube` is 100 mm long and is stretched, `tip` moves to the end
  shroud:  `root`, one 40 mm `segment` repeated, `tip`
Short, long and paired magazines are made by the game from the gun's own magazine.
"""
import math
import sys

from kit import Kit, arc, rounded, slot, smooth

BLACK, STEEL, GREY, RUB = "dark_steel", "steel", "ostrell_dark", "rubber"


def rail_clamp(k, length, width=0.026):
    """Foot that grips a rail, with cross bolts."""
    k.plate([(-length / 2, 0), (length / 2, 0), (length / 2, 0.007), (length / 2 - 0.004, 0.010), (-length / 2 + 0.004, 0.010), (-length / 2, 0.007)],
            width, BLACK, 0.001)
    for s in (1, -1):
        k.box((s * width / 2, 0, 0.0025), (0.005, length * 0.92, 0.006), BLACK, 0.001)
    for y in ([-length * 0.32, length * 0.32] if length > 0.04 else [0]):
        k.screw((width / 2 + 0.003, y, 0.003), 0.0038, 1, STEEL, hexed=True)


def eye(k, z):
    k.empty("eye_line", (0, 0, z))


# ---- sights ---------------------------------------------------------------
def sight_ring(k):
    rail_clamp(k, 0.030)
    k.box((0, 0, 0.013), (0.010, 0.012, 0.012), BLACK)
    k.lathe_ring([(-0.003, 0.0105), (-0.003, 0.0128), (0.003, 0.0128), (0.003, 0.0105), (-0.003, 0.0105)], BLACK, (0, 0, 0.031), sides=28)
    k.lathe_ring([(-0.001, 0.0092), (-0.001, 0.0106), (0.001, 0.0106), (0.001, 0.0092), (-0.001, 0.0092)], "brass", (0, 0, 0.031), sides=28)
    k.box((0, 0, 0.0235), (0.0012, 0.0015, 0.008), "brass", 0.0003)
    k.box((0, 0, 0.0445), (0.006, 0.006, 0.003), BLACK, 0.0008)
    eye(k, 0.031)


def sight_window(k):
    rail_clamp(k, 0.062)
    k.plate(rounded(-0.034, 0.009, 0.034, 0.020, 0.004), 0.030, GREY, 0.0015)
    # Hood round a tilted pane.
    k.plate(rounded(0.002, 0.018, 0.034, 0.056, 0.005), 0.036, GREY, 0.0015,
            cuts=[k.cut_box((0, 0.018, 0.037), (0.029, 0.06, 0.029))])
    k.box((0, 0.020, 0.037), (0.0288, 0.0015, 0.0285), "pane", 0.0002, rot=(-8, 0, 0))
    k.box((0, 0.0185, 0.037), (0.0012, 0.0008, 0.0012), "lamp_red", 0)
    k.tube(0, 0.004, 0.0065, STEEL, (0.0148, -0.018, 0.0150), rot=(0, 0, -90), sides=18)
    for i in range(3):
        k.box((-0.0155, -0.026 + i * 0.010, 0.0148), (0.0016, 0.006, 0.005), RUB, 0.0005)
    k.box((0, -0.024, 0.0205), (0.012, 0.006, 0.0015), "screen", 0.0003)
    eye(k, 0.037)


def scope_rings(k, ys, z, r):
    for y in ys:
        k.lathe_ring([(y - 0.007, r), (y - 0.007, r + 0.0035), (y + 0.007, r + 0.0035), (y + 0.007, r), (y - 0.007, r)], BLACK, (0, 0, z), sides=28)
        k.box((0, y, (z - r) / 2 + 0.003), (0.016, 0.013, z - r + 0.001), BLACK)
        for s in (1, -1):
            k.box((s * (r + 0.004), y, z), (0.006, 0.012, 0.009), BLACK, 0.001)
            k.screw((s * (r + 0.002), y + 0.0, z + 0.0045), 0.0022, 1, STEEL, axis="z")


def lens(k, y, r, z, front=True, look="visor_blue"):
    d = 1 if front else -1
    k.lathe([(y - 0.004 * d, 0), (y - 0.004 * d, r), (y - 0.002 * d, r * 0.6), (y - 0.0015 * d, 0)] if front else
            [(y + 0.0015, 0), (y + 0.002, r * 0.6), (y + 0.004, r), (y + 0.004, 0)], look, (0, 0, z), sides=28)


def scope(k, z, body, bell, ocular, back, front, turrets=True, collar=None):
    """Tube with an eye end at `back` and a wide end at `front`."""
    k.lathe([(back, ocular - 0.0025), (back, ocular), (back + 0.030, ocular), (back + 0.045, body), (front - 0.060, body), (front - 0.032, bell),
             (front - 0.001, bell), (front, bell - 0.001), (front, bell - 0.0025), (front - 0.010, bell - 0.0030), (front - 0.010, 0)],
            BLACK, (0, 0, z), sides=32)
    k.lathe([(back + 0.004, 0), (back + 0.004, ocular - 0.0024), (back, ocular - 0.0025)], BLACK, (0, 0, z), sides=32)
    lens(k, front - 0.005, bell - 0.003, z)
    k.lathe([(back + 0.0035, 0), (back + 0.0025, ocular * 0.5), (back + 0.0038, ocular - 0.0028), (back + 0.0060, 0)], "visor_blue", (0, 0, z), sides=28)
    for i in range(18):
        a = math.tau * i / 18
        k.box((ocular * math.cos(a), back + 0.020, z + ocular * math.sin(a)), (0.0018, 0.011, 0.0018), RUB, 0.0004, rot=(0, -math.degrees(a), 0))
    if turrets:
        mid = (back + front) / 2 - 0.004
        k.box((0, mid, z), (body * 2.1, 0.026, body * 2.1), BLACK, 0.003)
        for rot, at in (((90, 0, 0), (0, mid, z + body)), ((0, 0, -90), (body, mid, z))):
            k.lathe([(0, 0), (0, 0.009), (0.004, 0.009), (0.005, 0.0105), (0.013, 0.0105), (0.0145, 0.009), (0.0145, 0)], BLACK, at, rot, 20)
    if collar:
        k.lathe_ring([(collar, bell - 0.001), (collar, bell + 0.0008), (collar + 0.003, bell + 0.0008), (collar + 0.003, bell - 0.001), (collar, bell - 0.001)],
                     "brass", (0, 0, z), sides=32)


def sight_tube(k):
    rail_clamp(k, 0.046)
    k.box((0, 0, 0.012), (0.014, 0.040, 0.014), BLACK, 0.002)
    z = 0.033
    k.lathe_ring([(-0.034, 0.0125), (-0.034, 0.0155), (-0.026, 0.0165), (0.028, 0.0165), (0.036, 0.0172), (0.036, 0.0140), (-0.034, 0.0125)], BLACK, (0, 0, z), sides=32)
    lens(k, 0.026, 0.0138, z, look="pane")
    k.box((0, 0.018, z), (0.0009, 0.0005, 0.0009), "lamp_red", 0)
    k.lathe([(0, 0), (0, 0.0085), (0.007, 0.0085), (0.008, 0.0075), (0.008, 0)], BLACK, (0.0150, -0.004, z), (0, 0, -90), 18)
    k.lathe([(0, 0), (0, 0.006), (0.006, 0.006), (0.007, 0.005), (0.007, 0)], BLACK, (0, -0.004, z + 0.0155), (90, 0, 0), 16)
    eye(k, z)


def sight_scope26(k):
    rail_clamp(k, 0.092)
    scope_rings(k, (-0.032, 0.030), 0.040, 0.0125)
    scope(k, 0.040, 0.0125, 0.019, 0.0185, -0.095, 0.105, collar=0.080)
    # Flip-up cover, open.
    k.tube(0, 0.002, 0.0195, RUB, (0, 0.1065, 0.0800), rot=(12, 0, 0), sides=28)
    k.box((0, 0.106, 0.0600), (0.008, 0.004, 0.004), RUB, 0.0006)
    eye(k, 0.040)


def sight_scope12(k):
    rail_clamp(k, 0.130)
    scope_rings(k, (-0.048, 0.044), 0.049, 0.0150)
    scope(k, 0.049, 0.0150, 0.0275, 0.0210, -0.150, 0.170, collar=0.140)
    k.lathe_ring([(0.169, 0.0255), (0.169, 0.0278), (0.205, 0.0278), (0.205, 0.0262), (0.169, 0.0255)], BLACK, (0, 0, 0.049), sides=32)
    k.box((-0.021, -0.02, 0.055), (0.012, 0.014, 0.010), BLACK)
    k.lathe([(0, 0), (0, 0.005), (0.010, 0.005), (0.010, 0)], "visor", (-0.021, -0.028, 0.062), (90, 0, 0), 14)
    eye(k, 0.049)


def sight_warm(k):
    rail_clamp(k, 0.080)
    k.plate(smooth([(-0.062, 0.016), (-0.062, 0.050), (-0.040, 0.064), (0.040, 0.066), (0.068, 0.058), (0.070, 0.018), (0.040, 0.010), (-0.040, 0.010)], 3, closed=True),
            0.050, GREY, 0.003, segments=3)
    k.lathe([(0.055, 0), (0.055, 0.021), (0.080, 0.021), (0.083, 0.019), (0.083, 0.017), (0.074, 0.016), (0.074, 0)], BLACK, (0, 0, 0.038), sides=32)
    k.lathe([(0.0745, 0.0158), (0.0785, 0.009), (0.0800, 0)], "reef_amber", (0, 0, 0.038), sides=28)
    k.lathe([(-0.055, 0), (-0.055, 0.016), (-0.082, 0.019), (-0.090, 0.018), (-0.088, 0.013), (-0.070, 0.011), (-0.070, 0)][::-1], RUB, (0, 0, 0.038), sides=28)
    k.lathe([(-0.0715, 0), (-0.0700, 0.0108), (-0.069, 0)], "screen", (0, 0, 0.038), sides=20)
    for i in range(4):
        k.box((-0.014 + i * 0.013, 0, 0.0660), (0.010, 0.040, 0.0030), "warn_red" if i == 0 else RUB, 0.0008, rot=(0, 0, 0))
    for s in (1, -1):
        for i in range(6):
            k.box((s * 0.0252, -0.026 + i * 0.010, 0.034), (0.0016, 0.004, 0.026), BLACK, 0.0005)
    k.text("Warm sight", (0.0262, 0.0, 0.0555), 0.0062, "ink_pale", 1, font="BarlowCondensed-SemiBold.ttf")
    eye(k, 0.038)


# ---- muzzles --------------------------------------------------------------
def nut(k, r=0.0135, length=0.014):
    k.tube(0, length, r, STEEL, sides=6, edge=0.001)


def muzzle_hider(k):
    nut(k, 0.0120, 0.010)
    k.lathe([(0.008, 0), (0.008, 0.0105), (0.030, 0.0120), (0.047, 0.0125), (0.048, 0.0115), (0.048, 0.0085), (0.018, 0.0070), (0.018, 0)], BLACK, sides=30,
            cuts=[k.cut_plate(slot(0.021, 0.050, 0, 0.0042), 0.06, rot=(0, a, 0)) for a in (0, 60, 120)])


def muzzle_brake(k):
    nut(k, 0.0150)
    ports = [k.cut_plate(smooth([(y, -0.007), (y + 0.007, -0.007), (y + 0.010, 0.007), (y + 0.003, 0.007)], 2, closed=True), 0.09) for y in (0.018, 0.034, 0.050)]
    k.plate([(0.010, -0.014), (0.066, -0.0165), (0.070, -0.013), (0.070, 0.013), (0.066, 0.0165), (0.010, 0.014)], 0.038, BLACK, 0.0018,
            cuts=ports + [k.cut_tube(0.016, 0.09, 0.0065)])
    for y in (0.026, 0.042):
        k.tube(-0.0168, -0.0148, 0.0024, "bore", (0, y, 0), rot=(-90, 0, 0), sides=10)


def can(k, length, r, rings, mat, cap="dark_steel", nose=0.0062):
    nut(k, r * 0.86, 0.016)
    k.lathe([(0.012, 0), (0.012, r * 0.92), (0.016, r)] + [p for y in rings for p in ((y, r), (y + 0.0008, r - 0.0009), (y + 0.0022, r - 0.0009), (y + 0.003, r))]
            + [(length - 0.004, r), (length, r - 0.003), (length, nose), (length - 0.020, nose), (length - 0.020, 0)], mat, sides=32, angle=30)
    for i in range(12):
        a = math.tau * i / 12
        k.box((r * math.cos(a), 0.022, r * math.sin(a)), (0.0022, 0.010, 0.0030), cap, 0.0005, rot=(0, -math.degrees(a), 0))


def muzzle_hush34(k):
    can(k, 0.190, 0.0185, (0.045, 0.080, 0.115, 0.150), GREY)
    k.text("Hush 34", (0.0186, 0.062, 0), 0.0080, "ink_pale", 1)
    k.text("Hush 34", (-0.0186, 0.062, 0), 0.0080, "ink_pale", -1)


def muzzle_crew(k):
    can(k, 0.230, 0.0225, (0.040, 0.195), "canvas_olive")
    for y in (0.050, 0.120, 0.185):
        k.lathe_ring([(y, 0.0215), (y, 0.0236), (y + 0.010, 0.0236), (y + 0.010, 0.0215), (y, 0.0215)], "leather_dark", sides=32)
        k.box((0, y + 0.005, 0.0240), (0.012, 0.013, 0.003), STEEL, 0.0008)


def muzzle_thimble(k):
    can(k, 0.110, 0.0135, (0.034, 0.060, 0.086), BLACK, nose=0.0052)


def muzzle_choke(k):
    k.lathe([(0, 0), (0, 0.0135), (0.006, 0.0145), (0.012, 0.0145), (0.032, 0.0125), (0.040, 0.0120), (0.040, 0.0085), (0.012, 0.0095), (0.012, 0)], STEEL, sides=32)
    for i in range(20):
        a = math.tau * i / 20
        k.box((0.0145 * math.cos(a), 0.009, 0.0145 * math.sin(a)), (0.0014, 0.007, 0.0020), STEEL, 0.0004, rot=(0, -math.degrees(a), 0))


# ---- barrels --------------------------------------------------------------
def barrel(k, r, mat, tube=None, tip=None, tip_r=None):
    with k.node("root"):
        k.tube(-0.004, 0.022, max(r + 0.004, 0.0125), STEEL, sides=8, edge=0.0012)
    with k.node("tube"):
        if tube:
            tube(k)
        else:
            k.lathe([(0, 0), (0, r), (0.1, r), (0.1, 0)], mat, sides=28)
    with k.node("tip"):
        (tip or (lambda k: k.tube(-0.030, 0, tip_r or r, mat, inner=0.0042, depth=0.012, sides=28)))(k)


def barrel_long(k):
    def tip(k):
        k.tube(-0.050, 0, 0.0088, "blued", inner=0.0042, depth=0.012, sides=28)
        k.lathe_ring([(-0.048, 0.0085), (-0.048, 0.0118), (-0.034, 0.0118), (-0.034, 0.0085), (-0.048, 0.0085)], BLACK, sides=28)
        k.plate([(-0.046, 0.010), (-0.034, 0.010), (-0.038, 0.024), (-0.042, 0.024)], 0.003, BLACK, 0.0006)
    barrel(k, 0.0092, "blued", tip=tip)


def barrel_short(k):
    barrel(k, 0.0100, "blued", tip=lambda k: (k.tube(-0.026, 0, 0.0112, BLACK, inner=0.0046, depth=0.012, sides=28),
                                               k.lathe_ring([(-0.020, 0.0110), (-0.020, 0.0125), (-0.014, 0.0125), (-0.014, 0.0110), (-0.020, 0.0110)], "volt_red", sides=28)))


def barrel_heavy(k):
    def tube(k):
        flutes = [k.cut_box((0.0148 * math.cos(math.tau * i / 6), 0.05, 0.0148 * math.sin(math.tau * i / 6)), (0.0042, 0.2, 0.0046), rot=(0, -360 * i / 6, 0)) for i in range(6)]
        k.lathe([(0, 0), (0, 0.0145), (0.1, 0.0145), (0.1, 0)], "milled", sides=36, cuts=flutes)
    barrel(k, 0.0145, "milled", tube=tube, tip_r=0.0145)


def barrel_thin(k):
    barrel(k, 0.0068, "heat_tint", tip=lambda k: (k.tube(-0.030, 0, 0.0068, "blued", inner=0.0040, depth=0.012, sides=24),
                                                 k.tube(-0.014, 0, 0.0088, "blued", inner=0.0040, depth=0.012, sides=24)))


def barrel_lined(k):
    def tip(k):
        k.tube(-0.034, 0, 0.0108, "reef_bone", inner=0.0060, depth=0.014, sides=28)
        k.lathe_ring([(-0.010, 0.0044), (-0.010, 0.0062), (0.0008, 0.0062), (0.0008, 0.0044), (-0.010, 0.0044)], "brass", sides=24)
    barrel(k, 0.0102, "reef_bone", tip=tip)


# ---- shrouds --------------------------------------------------------------
W, LOW, HIGH = 0.040, -0.022, 0.034    # half height below and above the bore


def shroud_shape(inset=0.0):
    i = inset
    return [(-W / 2 + i, LOW + 0.008), (-W / 2 + 0.008, LOW + i), (W / 2 - 0.008, LOW + i), (W / 2 - i, LOW + 0.008), (W / 2 - i, 0.020), (0.011, HIGH - i), (-0.011, HIGH - i),
            (-W / 2 + i, 0.020)]


def extrude(k, y0, y1, mat, bevel=0.0012, cuts=(), hollow=True, shape=None):
    """Front-view outline run along the barrel, bored out for it."""
    outline = shape or shroud_shape()
    tunnel = [k.cut_tube(-0.1, 0.2, 0.0165)] if hollow else []
    # A plate turned a quarter so its thickness runs along +Y.
    return k.plate([(-x, z) for x, z in outline], y1 - y0, mat, bevel, at=(0, (y0 + y1) / 2, 0), rot=(0, 0, 90), cuts=tunnel + list(cuts))


def shroud(k, mat, segment, end_mat=None):
    with k.node("root"):
        extrude(k, 0, 0.014, end_mat or mat)
        k.screws([(0.007, 0.0)], W / 2, r=0.003)
    with k.node("segment"):
        segment(k)
    with k.node("tip"):
        extrude(k, -0.010, 0, end_mat or mat)


def shroud_slotted(k):
    def segment(k):
        cuts = [k.cut_plate(slot(0.006, 0.034, 0.004, 0.011), 0.2)]
        cuts.append(k.cut_box((0, 0.020, LOW), (0.012, 0.026, 0.02)))
        extrude(k, 0, 0.0402, GREY, 0.0008, cuts)
        for y in (0.010, 0.030):
            k.box((0, y, HIGH + 0.0015), (0.020, 0.0095, 0.0045), GREY, 0.0008)
    shroud(k, GREY, segment)


def shroud_closed(k):
    def segment(k):
        extrude(k, 0, 0.0402, "dray_olive", 0.0008)
        for s in (1, -1):
            k.box((s * W / 2, 0.020, -0.002), (0.0030, 0.028, 0.016), "dray_olive", 0.0012)
        k.box((0, 0.020, HIGH), (0.014, 0.030, 0.0025), RUB, 0.0008)
    shroud(k, "dray_olive", segment, RUB)


def shroud_wrapped(k):
    def segment(k):
        extrude(k, 0, 0.0402, GREY, 0.0006)
        for i in range(5):
            y = 0.004 + i * 0.008
            pts = [(x * 1.05, y + (0.003 if x > 0 else -0.003) * (1 if j % 2 else 0), (z - 0.006) * 1.05 + 0.006) for j, (x, z) in enumerate(shroud_shape())]
            k.sweep(pts, 0.0031, "cord", 6, closed=True, n=2)
    shroud(k, GREY, segment)


def shroud_bones(k):
    def segment(k):
        for a in (30, 150, 270):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            k.tube(0, 0.0402, 0.0034, "volt_alloy", (0.0195 * c, 0, 0.0195 * s + 0.002), sides=12, edge=0)
        k.lathe_ring([(0.018, 0.0172), (0.018, 0.0200), (0.022, 0.0200), (0.022, 0.0172), (0.018, 0.0172)], "volt_alloy", (0, 0, 0.002), sides=28)
    with k.node("root"):
        k.lathe_ring([(0, 0.0160), (0, 0.0235), (0.010, 0.0235), (0.010, 0.0160), (0, 0.0160)], "volt_alloy", (0, 0, 0.002), sides=32)
    with k.node("segment"):
        segment(k)
    with k.node("tip"):
        k.lathe_ring([(-0.008, 0.0160), (-0.008, 0.0235), (0, 0.0235), (0, 0.0160), (-0.008, 0.0160)], "volt_alloy", (0, 0, 0.002), sides=32)


# ---- front grips ----------------------------------------------------------
def under_foot(k, length):
    k.box((0, 0, 0.000), (0.024, length, 0.012), BLACK, 0.0015)
    k.screws([(0, 0.0005)], 0.012, r=0.0032, hexed=True)


def grip_stop(k):
    under_foot(k, 0.040)
    k.plate(smooth([(-0.018, -0.004), (0.020, -0.004), (0.018, -0.024), (0.010, -0.030), (0.002, -0.022), (-0.010, -0.010)], 4, closed=True), 0.022, RUB, 0.003, segments=3)


def grip_post(k):
    under_foot(k, 0.042)
    k.lathe([(0, 0), (0, 0.0165), (0.010, 0.0135)] + [p for i in range(8) for p in ((0.014 + i * 0.008, 0.0135), (0.017 + i * 0.008, 0.0150), (0.020 + i * 0.008, 0.0135))]
            + [(0.082, 0.0150), (0.092, 0.0160), (0.095, 0.0145), (0.095, 0)], RUB, (0, 0, -0.003), (-90, 0, 0), 24, angle=50)


def grip_slant(k):
    under_foot(k, 0.060)
    k.plate(smooth([(-0.030, -0.004), (0.028, -0.004), (0.014, -0.034), (-0.004, -0.056), (-0.020, -0.050), (-0.018, -0.026)], 4, closed=True), 0.026, GREY, 0.006, segments=4)
    for i in range(5):
        k.box((0, 0.0205 - i * 0.0058, -0.012 - i * 0.0085), (0.022, 0.0035, 0.0030), RUB, 0.0008, rot=(-35, 0, 0))


def grip_legs(k):
    under_foot(k, 0.050)
    k.box((0, 0.020, -0.010), (0.034, 0.016, 0.014), BLACK, 0.002)
    for s in (1, -1):
        with k.node("leg_right" if s > 0 else "leg_left", (s * 0.016, 0.022, -0.012)):
            t = 14
            for a, b, r, m in ((0, 0.080, 0.0060, BLACK), (0.075, 0.165, 0.0042, STEEL), (0.160, 0.182, 0.0078, RUB)):
                k.tube(a, b, r, m, (s * 0.016, 0.022, -0.012), rot=(-80, 0, -s * t), sides=16)
            k.tube(0.072, 0.080, 0.0075, "volt_red", (s * 0.016, 0.022, -0.012), rot=(-80, 0, -s * t), sides=16)


def grip_ballast(k):
    under_foot(k, 0.070)
    k.lathe([(-0.050, 0), (-0.050, 0.014), (-0.044, 0.018), (0.044, 0.018), (0.050, 0.014), (0.050, 0)], "harrow_yellow", (0, 0, -0.024), sides=28, bevel=0.001)
    for y in (-0.030, 0.024):
        k.lathe_ring([(y, 0.0176), (y, 0.0195), (y + 0.006, 0.0195), (y + 0.006, 0.0176), (y, 0.0176)], BLACK, (0, 0, -0.024), sides=28)
    k.text("0.5 kg", (0.0181, 0, -0.024), 0.0090, "ink", 1)
    k.text("0.5 kg", (-0.0181, 0, -0.024), 0.0090, "ink", -1)


# ---- lights ---------------------------------------------------------------
def clip(k):
    k.box((0, 0, 0.003), (0.018, 0.030, 0.008), BLACK, 0.0015)
    k.screws([(0, 0.003)], 0.009, r=0.0028)


def lamp_head(k, y, r, z, mat):
    k.lathe([(y - 0.030, 0), (y - 0.030, r * 0.7), (y - 0.014, r), (y - 0.001, r), (y, r - 0.001), (y, r - 0.002), (y - 0.004, r - 0.0025), (y - 0.008, r * 0.4), (y - 0.008, 0)],
            mat, (0, 0, z), sides=28)
    k.lathe([(y - 0.0045, r - 0.0026), (y - 0.0035, r * 0.5), (y - 0.0032, 0)], "lamp", (0, 0, z), sides=24)


def light_torch(k):
    clip(k)
    k.tube(-0.050, 0.030, 0.0105, BLACK, (0, 0, 0.0170), sides=28)
    for i in range(6):
        k.lathe_ring([(-0.036 + i * 0.006, 0.0102), (-0.036 + i * 0.006, 0.0114), (-0.033 + i * 0.006, 0.0114), (-0.033 + i * 0.006, 0.0102), (-0.036 + i * 0.006, 0.0102)], BLACK, (0, 0, 0.0170), sides=28)
    lamp_head(k, 0.052, 0.0150, 0.0170, BLACK)
    k.tube(-0.055, -0.049, 0.0065, "dray_orange", (0, 0, 0.0170), sides=18)
    k.empty("lamp", (0, 0.053, 0.0170))


def light_flood(k):
    clip(k)
    k.plate(rounded(-0.030, 0.006, 0.030, 0.040, 0.006), 0.050, "dray_grey", 0.003, segments=3)
    k.box((0, 0.0300, 0.023), (0.042, 0.003, 0.026), BLACK, 0.001)
    for x in (-0.013, 0, 0.013):
        k.box((x, 0.0315, 0.023), (0.010, 0.002, 0.020), "lamp", 0.0006)
    for i in range(5):
        k.box((0, -0.022 + i * 0.008, 0.0408), (0.044, 0.003, 0.004), BLACK, 0.0008)
    k.empty("lamp", (0, 0.034, 0.023))


def light_line(k):
    clip(k)
    k.plate(rounded(-0.026, 0.005, 0.026, 0.023, 0.004), 0.020, GREY, 0.0018)
    k.tube(0.024, 0.030, 0.0060, STEEL, (0, 0, 0.015), inner=0.0035, depth=0.004, sides=20)
    k.lathe([(0.0258, 0.0034), (0.027, 0)], "lamp_red", (0, 0, 0.015), sides=14)
    k.box((0, -0.010, 0.0235), (0.010, 0.012, 0.0025), "warn_red", 0.0008)
    k.empty("lamp", (0, 0.031, 0.015))


def light_range(k):
    clip(k)
    k.plate(rounded(-0.036, 0.006, 0.036, 0.034, 0.005), 0.036, GREY, 0.0025)
    for x, r in ((-0.0085, 0.0068), (0.0085, 0.0050)):
        k.tube(0.030, 0.042, r + 0.0018, BLACK, (x, 0, 0.020), inner=r, depth=0.005, sides=22)
        k.lathe([(0.0372, r), (0.0390, 0)], "visor_gold", (x, 0, 0.020), sides=18)
    k.box((0, -0.0362, 0.022), (0.024, 0.002, 0.014), "screen", 0.0005)
    k.box((0, -0.0374, 0.022), (0.014, 0.001, 0.004), "readout", 0)
    k.empty("lamp", (0, 0.043, 0.020))


# ---- stocks ---------------------------------------------------------------
def stem(k, length, r=0.0135):
    k.box((0, -0.004, 0), (0.030, 0.008, 0.040), BLACK, 0.002)
    k.tube(-length, 0, r, BLACK, sides=24)


def butt(k, y, z0, z1, width=0.034, mat=RUB):
    k.plate(rounded(y - 0.014, z0, y, z1, 0.005), width, mat, 0.003, segments=3)
    for i in range(int((z1 - z0 - 0.02) / 0.009)):
        k.box((0, y - 0.0142, z0 + 0.014 + i * 0.009), (width * 0.8, 0.0022, 0.004), mat, 0.0007)


def stock_heavy(k):
    stem(k, 0.080)
    k.plate(smooth([(-0.050, 0.022), (-0.236, 0.024), (-0.238, -0.084), (-0.206, -0.084), (-0.130, -0.034), (-0.052, -0.022)], 3, closed=True), 0.038, GREY, 0.005, segments=3,
            holes=[smooth([(-0.200, -0.012), (-0.140, -0.010), (-0.150, -0.022), (-0.200, -0.056)], 3, closed=True)])
    k.box((0, -0.140, 0.0245), (0.026, 0.130, 0.007), RUB, 0.002)
    for s in (1, -1):
        k.box((s * 0.0195, -0.110, 0.008), (0.0025, 0.090, 0.010), BLACK, 0.001)
    k.screws([(-0.070, 0.0), (-0.222, 0.010), (-0.222, -0.066)], 0.019, r=0.0036)
    butt(k, -0.236, -0.090, 0.030, 0.040)


def stock_wire(k):
    k.box((0, -0.006, 0), (0.030, 0.012, 0.040), BLACK, 0.002)
    k.tube(-0.018, 0.018, 0.0055, STEEL, (0, -0.014, 0.0), rot=(0, 0, 90), sides=16)
    for s in (1, -1):
        k.sweep([(s * 0.013, -0.014, 0.002), (s * 0.013, -0.120, 0.004), (s * 0.013, -0.190, 0.004), (s * 0.013, -0.200, -0.020), (s * 0.013, -0.200, -0.070), (s * 0.010, -0.194, -0.082)],
                0.0040, STEEL, 10)
    for y, z in ((-0.200, -0.030), (-0.195, -0.080), (-0.110, 0.004)):
        k.tube(-0.013, 0.013, 0.0036, STEEL, (0, y, z), rot=(0, 0, 90), sides=12)
    k.box((0, -0.202, -0.030), (0.034, 0.008, 0.078), RUB, 0.003)


def stock_none(k):
    k.plate(rounded(-0.018, -0.022, 0, 0.022, 0.006), 0.032, BLACK, 0.003, segments=3)
    k.sweep([(0.008, -0.016, 0), (0.008, -0.030, 0), (-0.008, -0.030, 0), (-0.008, -0.016, 0)], 0.0022, STEEL, 8)


def stock_cheek(k):
    stem(k, 0.090)
    k.plate(smooth([(-0.045, 0.018), (-0.228, 0.014), (-0.230, -0.086), (-0.200, -0.086), (-0.150, -0.060), (-0.100, -0.026), (-0.048, -0.020)], 3, closed=True), 0.034, "walnut", 0.006, segments=4)
    k.plate(rounded(-0.190, 0.030, -0.070, 0.050, 0.009), 0.036, "leather", 0.006, segments=4)
    for y in (-0.165, -0.095):
        k.tube(0.010, 0.036, 0.0035, STEEL, (0, y, 0), rot=(90, 0, 0), sides=12)
        k.tube(-0.022, 0.022, 0.0048, STEEL, (0, y, 0.006), rot=(0, 0, 90), sides=12)
    butt(k, -0.228, -0.092, 0.020, 0.036)


def stock_sprung(k):
    stem(k, 0.060, 0.0150)
    k.tube(-0.150, -0.050, 0.0085, STEEL, sides=20)
    turns = 9
    k.sweep([(0.0125 * math.cos(math.tau * t / 14), -0.062 - 0.080 * t / (14 * turns), 0.0125 * math.sin(math.tau * t / 14)) for t in range(14 * turns + 1)], 0.0021, "volt_yellow", 6, n=0)
    k.tube(-0.158, -0.142, 0.0165, BLACK, sides=24)
    k.plate([(-0.150, 0.018), (-0.222, 0.020), (-0.222, -0.078), (-0.204, -0.078), (-0.176, -0.020), (-0.150, -0.018)], 0.034, GREY, 0.004, segments=3)
    k.sweep([(0, -0.030, -0.016), (0, -0.120, -0.034), (0, -0.212, -0.066)], 0.0050, BLACK, 12)
    butt(k, -0.222, -0.086, 0.026, 0.038)


# ---- magazines ------------------------------------------------------------
def mag_drum(k):
    k.box((0, 0, -0.012), (0.024, 0.056, 0.034), BLACK, 0.002)
    r = 0.056
    k.lathe([(-0.031, 0), (-0.031, r - 0.004), (-0.027, r), (0.027, r), (0.031, r - 0.004), (0.031, 0)], GREY, (0, 0, -0.080), (0, 0, 90), 40)
    for s in (1, -1):
        k.lathe([(0, 0), (0, 0.044), (0.002, 0.043), (0.002, 0)], BLACK, (s * 0.031, 0, -0.080), (0, 0, -90 * s), 36)
        k.lathe([(0, 0), (0, 0.012), (0.005, 0.011), (0.005, 0)], STEEL, (s * 0.032, 0, -0.080), (0, 0, -90 * s), 20)
        for i in range(12):
            a = math.tau * i / 12
            k.box((s * 0.0335, 0.032 * math.cos(a), -0.080 + 0.032 * math.sin(a)), (0.0018, 0.016, 0.004), STEEL, 0.0006, rot=(math.degrees(a), 0, 0))


def mag_sealed(k):
    """Rubber collar and flap that go round the gun's own magazine at the well."""
    k.plate(rounded(-0.040, -0.026, 0.040, 0.004, 0.006), 0.034, RUB, 0.003, segments=3, cuts=[k.cut_box((0, 0, -0.01), (0.0235, 0.064, 0.08))])
    k.box((0.0175, 0, -0.011), (0.0025, 0.030, 0.012), "volt_yellow", 0.0008)
    k.box((-0.0175, 0, -0.011), (0.0025, 0.030, 0.012), "volt_yellow", 0.0008)


# ---- handles --------------------------------------------------------------
def grip_outline(grow=0.0):
    g = grow
    return smooth([(-0.022 - g, 0.030), (0.020 + g, 0.028), (0.016 + g, 0.004), (0.010 + g, -0.030), (0.001 + g, -0.066), (-0.040 - g, -0.062), (-0.036 - g, -0.030), (-0.026 - g, 0.004)], 4, closed=True)


def handle_foot(k, mat=BLACK, w=0.032):
    k.plate([(-0.044, -0.070), (0.004, -0.075), (0.005, -0.067), (-0.043, -0.062)], w, mat, 0.0015)


def handle_rough(k):
    k.plate(grip_outline(0.001), 0.032, RUB, 0.008, segments=4)
    for s in (1, -1):
        for row in range(8):
            for col in range(4):
                z = 0.014 - row * 0.0095
                k.box((s * 0.0160, -0.012 + col * 0.0085 + z * 0.28 - 0.002, z), (0.0024, 0.0050, 0.0050), RUB, 0.0008, rot=(45, 0, 0))
    handle_foot(k)


def handle_cord(k):
    k.plate(grip_outline(-0.004), 0.021, BLACK, 0.006, segments=3)
    k.wrap((0, 0.002, 0.026), (0, -0.0195, -0.060), 0.0150, 0.0222, 15, 0.0031, "cord")
    handle_foot(k, STEEL, 0.030)
    k.sweep([(0.007, -0.020, -0.070), (0.007, -0.022, -0.084), (-0.007, -0.022, -0.084), (-0.007, -0.020, -0.070)], 0.0018, STEEL, 8)


def handle_slim(k):
    k.plate(grip_outline(-0.004), 0.023, "volt_alloy", 0.004, segments=3, holes=[
        smooth([(-0.014, 0.010), (0.006, 0.010), (-0.001, -0.022), (-0.018, -0.022)], 3, closed=True), smooth([(-0.021, -0.030), (-0.004, -0.030), (-0.011, -0.054), (-0.028, -0.054)], 3, closed=True)])
    handle_foot(k, "volt_yellow", 0.024)


def handle_warm(k):
    k.plate(grip_outline(0.001), 0.034, "leather_dark", 0.009, segments=4)
    for i in range(4):
        t = i / 3
        y = 0.0 - 0.020 * t
        for s in (1, -1):
            k.sweep([(s * 0.0172, y - 0.013, 0.012 - 0.060 * t), (s * 0.0178, y, 0.016 - 0.060 * t), (s * 0.0172, y + 0.013, 0.012 - 0.060 * t)], 0.0012, "copper", 6)
    handle_foot(k, "dray_orange", 0.034)
    k.box((0, -0.0445, -0.066), (0.012, 0.002, 0.004), "lamp_red", 0.0004)


NAMES = """sight_ring sight_window sight_tube sight_scope26 sight_scope12 sight_warm muzzle_hider muzzle_brake muzzle_hush34 muzzle_crew
muzzle_thimble muzzle_choke barrel_long barrel_short barrel_heavy barrel_thin barrel_lined shroud_slotted shroud_closed shroud_wrapped shroud_bones
grip_stop grip_post grip_slant grip_legs grip_ballast light_torch light_flood light_line light_range stock_heavy stock_wire stock_none stock_cheek
stock_sprung mag_drum mag_sealed handle_rough handle_cord handle_slim handle_warm""".split()

if __name__ == "__main__":
    for name in sys.argv[1:] or NAMES:
        kit = Kit(name)
        globals()[name](kit)
        kit.export("parts")
