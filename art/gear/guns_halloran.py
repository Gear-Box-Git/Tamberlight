"""Halloran Volt guns: Long 44 (rail long gun), Spark (short gun) and Sprint (pistol).

Racing thinking: anything that can be cut away has been. Copper coils in open sight, a hot
muzzle, black composite, small red and yellow touches. See GUNS.md for the layout.
"""
import math
import sys

from kit import Kit, arc, rounded, slot, smooth

CONDENSED = "BarlowCondensed-SemiBold.ttf"


# ---- shared shapes -------------------------------------------------------
def trigger(k, y, z, width=0.006, drop=0.020):
    """Flat skeleton trigger with a drilled web."""
    with k.node("trigger", (0, y, z)):
        k.plate([(y - 0.005, z + 0.006), (y + 0.005, z + 0.006), (y + 0.0045, z - drop), (y - 0.0005, z - drop - 0.0015), (y - 0.0035, z - drop * 0.5)],
                width, "volt_red", 0.0009, holes=[slot(y - 0.0016, y + 0.0022, z - drop * 0.45, 0.0036, 4)])


def coils(k, y0, y1, count, r, core, z, turns=5):
    """Row of copper windings between dark end plates, on a thin core."""
    step = (y1 - y0) / count
    k.tube(y0 - 0.004, y1 + 0.004, core, "dark_steel", (0, 0, z), sides=16)
    for i in range(count):
        a, b = y0 + i * step + step * 0.12, y0 + (i + 1) * step - step * 0.12
        prof = [(a, core)]
        for t in range(turns):
            y = a + (b - a) * t / turns
            w = (b - a) / turns
            prof += [(y + w * 0.08, r * 0.90), (y + w * 0.5, r), (y + w * 0.92, r * 0.90)]
        k.lathe(prof + [(b, core)], "coil", (0, 0, z), sides=14, angle=80)
        for y in (a - step * 0.055, b + step * 0.055):
            k.lathe([(y - step * 0.05, core), (y - step * 0.05, r * 1.10), (y + step * 0.05, r * 1.10), (y + step * 0.05, core)], "rubber", (0, 0, z), sides=20)


def windowed(k, y0, y1, r, thick, z, count, length, height, mat, angles=(0, 90, 180, 270), sides=32, collar=0.0016):
    """Round shroud with rows of windows. angles are where the rows sit, 0 to the right, 90 on top."""
    step = (y1 - y0) / count
    cuts = []
    for a in angles:
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for i in range(count):
            y = y0 + (i + 0.5) * step
            cuts.append(k._cutter(k.plate(slot(y - length / 2, y + length / 2, 0, height, 5), r * 1.0, "cut", 0,
                                          at=(c * r, 0, z + s * r), rot=(0, -a, 0))))
    e = 0.0015
    k.lathe_ring([(y0, r - thick), (y0, r - e), (y0 + e, r), (y1 - e, r), (y1, r - e), (y1, r - thick), (y0, r - thick)], mat, (0, 0, z), sides=sides, cuts=cuts)
    for y in (y0, y1 - 0.012):
        k.lathe_ring([(y, r - thick), (y, r + collar), (y + 0.012, r + collar), (y + 0.012, r - thick), (y, r - thick)], mat, (0, 0, z), sides=sides)


def spring(k, y0, y1, r, wire, turns, z, mat="steel"):
    steps = turns * 12
    k.sweep([(r * math.cos(math.tau * i / 12), y0 + (y1 - y0) * i / steps, z + r * math.sin(math.tau * i / 12)) for i in range(steps + 1)], wire, mat, 6, n=0)


def ported(k, y0, y1, r, z, rows=6, per=3, bore=0.004):
    """Heat-stained muzzle with rows of square vents."""
    cuts = []
    step = (y1 - y0 - 0.010) / per
    for j in range(rows):
        a = 360 * j / rows
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        for i in range(per):
            y = y0 + 0.006 + (i + 0.5) * step
            cuts.append(k.cut_box((c * r, y, z + s * r), (r * 0.9, step * 0.62, r * 0.42), (0, -a, 0)))
    k.lathe([(y0, 0), (y0, r * 0.80), (y0 + 0.004, r), (y1 - 0.003, r), (y1, r * 0.90), (y1, bore), (y1 - 0.02, bore), (y1 - 0.02, 0)], "heat_tint", (0, 0, z), sides=32, cuts=cuts)


def grip(k, top, bottom, front, back, lean, width, mat="rubber", foot="volt_yellow", sides=True):
    """Slim straight grip, ribbed in front, with a coloured foot plate."""
    h = top - bottom
    out = [(back, top), (front, top), (front - lean * 0.2, top - h * 0.18), (front - lean, bottom), (back - lean, bottom), (back - lean * 0.25, top - h * 0.30)]
    k.plate(out, width, mat, 0.0045, segments=3)
    for i in range(6):
        t = 0.24 + i * 0.115
        for s in (1, -1) if sides else ():
            k.box((s * width / 2, (front + back) / 2 - lean * t, top - h * t), (0.0018, (front - back) * 0.66, h * 0.045), mat, 0.0006, rot=(8, 0, 0))
        edge = front - lean * (0.2 + 0.8 * (t - 0.18) / 0.82)   # follows the front of the outline
        k.box((0, edge - 0.0008, top - h * t), (width * 0.62, 0.0044, h * 0.050), mat, 0.0010)
    k.box((0, (front + back) / 2 - lean - 0.001, bottom - 0.0015), (width + 0.004, front - back + 0.006, 0.005), foot, 0.0012)


def cable(k, points, r=0.0016, mat="rubber"):
    k.sweep(points, r, mat, 8, n=5)


def lever(k, at, side=-1, length=0.020, mat="volt_yellow"):
    x, y, z = at
    with k.node("mode_lever", at):
        k.tube(0, 0.004, 0.0060, "steel", (x, y, z), rot=(0, 0, -90 * side), sides=18)
        k.box((x + side * 0.0045, y + length * 0.42, z + 0.002), (0.0032, length, 0.0052), mat, 0.0010, rot=(10, 0, 0))


# ---- Long 44 -------------------------------------------------------------
def long44():
    k = Kit("volt_long44")
    bore = 0.082
    # Receiver: two alloy side frames cut to a truss, with the works showing between them.
    frame = [(-0.062, 0.058), (-0.050, 0.036), (0.090, 0.036), (0.098, 0.030), (0.140, 0.030), (0.150, 0.040), (0.188, 0.052), (0.188, 0.108),
             (0.176, 0.114), (-0.036, 0.114), (-0.062, 0.100)]
    holes = [[(-0.026, 0.060), (0.004, 0.060), (-0.026, 0.092)], [(0.014, 0.060), (0.014, 0.100), (-0.020, 0.100)],
             [(0.026, 0.060), (0.062, 0.060), (0.026, 0.096)], [(0.072, 0.064), (0.072, 0.100), (0.038, 0.100)],
             [(0.084, 0.064), (0.124, 0.064), (0.084, 0.100)], [(0.134, 0.068), (0.134, 0.102), (0.096, 0.102)]]
    for s in (1, -1):
        k.plate(frame, 0.0050, "volt_alloy", 0.0009, x=s * 0.0160, holes=holes)
        for y, z in ((-0.050, 0.064), (-0.044, 0.104), (0.020, 0.107), (0.079, 0.107), (0.160, 0.104), (0.176, 0.060), (0.132, 0.044), (0.090, 0.048), (0.020, 0.048)):
            k.screw((s * 0.0185, y, z), 0.0027, s, mat="dark_steel", hexed=False)
        k.box((s * 0.0190, 0.156, 0.083), (0.0012, 0.030, 0.022), "ink_pale", 0.0004)
        k.text("44", (s * 0.0198, 0.156, 0.083), 0.018, "ink", s)
    k.text("HALLORAN VOLT", (0.0188, 0.052, 0.0425), 0.0072, "ink", 1, spacing=1.05)
    k.text("HALLORAN VOLT", (-0.0188, 0.052, 0.0425), 0.0072, "ink", -1, spacing=1.05)
    k.box((0, 0.064, 0.1115), (0.0275, 0.240, 0.0050), "volt_black", 0.0010)
    k.box((0, 0.062, 0.0405), (0.0275, 0.200, 0.0080), "volt_black", 0.0010)
    k.box((0, 0.176, bore), (0.0270, 0.016, 0.050), "volt_black", 0.0010)
    k.box((0, -0.054, 0.080), (0.0270, 0.013, 0.038), "volt_black", 0.0010)
    for i in range(12):
        k.box((0, -0.044 + i * 0.0185, 0.1160), (0.0190, 0.0100, 0.0046), "volt_black", 0.0008)
    # Three storage cans and the feed carriage inside.
    for i in range(3):
        y = 0.066 + i * 0.030
        k.tube(-0.0125, 0.0125, 0.0115, ("volt_black", "copper", "volt_black")[i], (0, y, 0.0700), rot=(0, 0, 90), sides=20)
        k.tube(-0.0132, 0.0132, 0.0050, "brass", (0, y, 0.0700), rot=(0, 0, 90), sides=14)
    k.tube(-0.048, 0.168, 0.0060, "steel", (0, 0, 0.0955), sides=16)
    with k.node("bolt", (0, 0.020, 0.0955)):
        k.box((0, 0.020, 0.0940), (0.0225, 0.046, 0.0200), "steel", 0.0018)
        k.tube(0.000, 0.040, 0.0090, "volt_red", (0, 0, 0.0955), sides=20)
        k.box((0.0205, 0.030, 0.1000), (0.0120, 0.010, 0.0070), "volt_yellow", 0.0014)
    # Charge indicator: five small lamps on the rail's left edge.
    k.box((-0.0150, -0.020, 0.1125), (0.0040, 0.040, 0.0050), "dark_steel", 0.0008)
    for i in range(5):
        k.box((-0.0172, -0.034 + i * 0.007, 0.1125), (0.0008, 0.0040, 0.0020), "readout" if i < 4 else "lamp_red", 0)
    trigger(k, 0.040, 0.037)
    k.sweep([(0, 0.014, 0.037), (0, 0.018, 0.012), (0, 0.036, 0.004), (0, 0.058, 0.008), (0, 0.068, 0.022), (0, 0.072, 0.037)], 0.0019, "volt_alloy", 8, flat=2.6)
    # Magazine well and slug cell.
    k.plate([(0.086, 0.034), (0.142, 0.034), (0.140, 0.018), (0.086, 0.018)], 0.0310, "volt_black", 0.0015)
    with k.node("mag", (0, 0.113, 0.030)):
        k.plate([(0.0905, 0.034), (0.1355, 0.034), (0.1325, -0.046), (0.0875, -0.046)], 0.0220, "volt_black", 0.0022)
        for i in range(8):
            for s in (1, -1):
                k.box((s * 0.0112, 0.1110 - i * 0.0003, 0.008 - i * 0.0064), (0.0016, 0.033, 0.0032), "volt_black", 0.0007)
        k.box((0, 0.1095, -0.0480), (0.0260, 0.0510, 0.0055), "volt_yellow", 0.0014)
        k.box((0.0115, 0.1310, -0.018), (0.0012, 0.0022, 0.044), "readout", 0)

    k.lathe([(0.186, 0), (0.186, 0.0315), (0.200, 0.0315), (0.204, 0.0275), (0.204, 0)], "volt_alloy", (0, 0, bore), sides=36)
    with k.node("std_barrel", (0, 0.204, bore)):
        coils(k, 0.214, 0.782, 7, 0.0178, 0.0085, bore, 5)
        k.tube(0.200, 0.968, 0.0074, "dark_steel", (0, 0, bore), sides=20)
        k.lathe([(0.800, 0), (0.800, 0.0135), (0.822, 0.0135), (0.826, 0.0105), (0.826, 0)], "steel", (0, 0, bore), sides=28)
        spring(k, 0.828, 0.940, 0.0106, 0.0021, 12, bore)
        k.lathe([(0.938, 0), (0.938, 0.0135), (0.950, 0.0135), (0.950, 0)], "steel", (0, 0, bore), sides=6)
        ported(k, 0.948, 1.060, 0.0190, bore, 6, 4, 0.0050)
    with k.node("std_shroud", (0, 0.204, bore)):
        windowed(k, 0.204, 0.800, 0.0275, 0.0030, bore, 7, 0.060, 0.0200, "volt_black", (0, 180, 90))
        k.box((0, 0.498, bore - 0.0275), (0.0140, 0.560, 0.0060), "volt_alloy", 0.0010)
        for i in range(12):
            k.box((0, 0.246 + i * 0.0460, bore - 0.0310), (0.0145, 0.0200, 0.0030), "volt_alloy", 0.0007)
        # Power leads clipped along the top edges.
        for s in (1, -1):
            cable(k, [(s * 0.0120, 0.200, 0.110)] + [(s * 0.0200, 0.240 + i * 0.090, bore + 0.0215) for i in range(6)] + [(s * 0.0200, 0.770, bore + 0.0190)], 0.0021)
            for i in range(7):
                k.box((s * 0.0200, 0.2465 + i * 0.0852, bore + 0.0212), (0.0066, 0.0050, 0.0066), "volt_yellow" if i % 2 else "volt_red", 0.0009, rot=(0, s * 45, 0))
    with k.node("std_front_grip", (0, 0.640, bore - 0.0325)):
        k.box((0, 0.640, bore - 0.0360), (0.0300, 0.036, 0.0090), "volt_alloy", 0.0018)
        for s in (1, -1):
            top, foot = (s * 0.012, 0.640, bore - 0.040), (s * 0.090, 0.664, -0.150)
            knee = tuple(a + (b - a) * 0.60 for a, b in zip(top, foot))
            band = tuple(a + (b - a) * 0.68 for a, b in zip(top, foot))
            toe = tuple(a + (b - a) * 0.95 for a, b in zip(top, foot))
            k.sweep([top, knee], 0.0058, "volt_black", 14, n=0)
            k.sweep([knee, band], 0.0070, "volt_red", 14, n=0)
            k.sweep([band, toe], 0.0040, "steel", 12, n=0)
            k.lathe([(-0.008, 0), (-0.008, 0.0050), (-0.004, 0.0085), (0.004, 0.0085), (0.008, 0.0050), (0.008, 0)], "rubber", foot, (90, 0, 0), 16)
            k.tube(-0.006, 0.006, 0.0075, "steel", (s * 0.012, 0.640, bore - 0.0400), sides=16)
    with k.node("std_sight", (0, 0.06, 0.1185)):
        # A short fixed glass on two light rings.
        gz = 0.1475
        k.lathe([(-0.046, 0), (-0.046, 0.0125), (-0.044, 0.0142), (-0.012, 0.0142), (-0.004, 0.0105), (0.090, 0.0105), (0.106, 0.0150), (0.150, 0.0150), (0.152, 0.0140), (0.152, 0.0125),
                 (0.146, 0.0120), (0.146, 0)], "volt_black", (0, 0, gz), sides=32)
        k.lathe([(0.1465, 0.0119), (0.1490, 0.006), (0.1498, 0)], "visor_gold", (0, 0, gz), sides=28)
        k.lathe([(-0.0464, 0), (-0.0464, 0.0112), (-0.0458, 0.0112), (-0.0458, 0)], "glass", (0, 0, gz), sides=28)
        for y in (0.010, 0.074):
            k.lathe_ring([(y, 0.0104), (y, 0.0130), (y + 0.012, 0.0130), (y + 0.012, 0.0104), (y, 0.0104)], "volt_alloy", (0, 0, gz), sides=28)
            k.plate([(y, 0.1175), (y + 0.012, 0.1175), (y + 0.012, 0.1385), (y, 0.1385)], 0.0120, "volt_alloy", 0.0010, holes=[slot(y + 0.003, y + 0.009, 0.1285, 0.0056, 5)])
            k.box((0, y + 0.006, 0.1195), (0.0240, 0.015, 0.0050), "volt_alloy", 0.0010)
        k.tube(0, 0.0095, 0.0070, "dark_steel", (0, 0.046, gz + 0.0098), rot=(90, 0, 0), sides=20)
        k.tube(0, 0.0085, 0.0065, "dark_steel", (0.0098, 0.046, gz), rot=(0, 0, -90), sides=20)
        k.lathe_ring([(-0.030, 0.0140), (-0.030, 0.0147), (-0.027, 0.0147), (-0.027, 0.0140), (-0.030, 0.0140)], "volt_yellow", (0, 0, gz), sides=32)
    with k.node("std_handle", (0, 0, 0.030)):
        grip(k, 0.034, -0.062, 0.018, -0.018, 0.020, 0.0250)
    with k.node("std_stock", (0, -0.062, bore)):
        k.box((0, -0.0665, 0.080), (0.0310, 0.011, 0.040), "volt_alloy", 0.0015)
        for z in (0.0900, 0.0690):
            k.tube(-0.330, -0.066, 0.0062, "steel" if z > 0.08 else "volt_black", (0, 0, z), sides=16)
        k.plate([(-0.200, 0.058), (-0.186, 0.058), (-0.176, 0.080), (-0.176, 0.100), (-0.200, 0.100)], 0.0220, "volt_alloy", 0.0015, holes=[slot(-0.196, -0.181, 0.080, 0.007, 4)])
        k.box((0, -0.198, 0.1185), (0.0280, 0.105, 0.0060), "rubber", 0.0026, segments=3)
        k.box((0, -0.198, 0.1145), (0.0200, 0.088, 0.0040), "volt_alloy", 0.0010)
        for y in (-0.226, -0.170):
            k.tube(0.090, 0.1145, 0.0035, "steel", (0, y, 0), rot=(90, 0, 0), sides=12)
        k.lathe([(-0.005, 0), (-0.005, 0.0090), (0.005, 0.0090), (0.005, 0)], "volt_red", (0, -0.198, 0.1020), (90, 0, 0), 20)
        k.tube(0.090, 0.1145, 0.0026, "steel", (0, -0.198, 0), rot=(90, 0, 0), sides=12)
        k.plate([(-0.346, -0.030), (-0.332, -0.030), (-0.322, 0.056), (-0.322, 0.106), (-0.336, 0.128), (-0.346, 0.128)], 0.0260, "volt_black", 0.0022,
                holes=[slot(-0.3425, -0.3355, z, 0.006, 3) for z in (0.000, 0.018, 0.036)])
        k.box((0, -0.3520, 0.049), (0.0320, 0.013, 0.164), "rubber", 0.0045, segments=3)
        for i in range(9):
            k.box((0, -0.3585, -0.018 + i * 0.0170), (0.0290, 0.0022, 0.0050), "rubber", 0.0006)

    k.empty("mount_sight", (0, 0.060, 0.1183))
    k.empty("mount_barrel", (0, 0.204, bore))
    k.empty("mount_shroud", (0, 0.204, bore))
    k.empty("mount_front_grip", (0, 0.460, bore - 0.0325))
    k.empty("mount_light", (0.0285, 0.720, bore), (0, 90, 0))
    k.empty("mount_stock", (0, -0.062, bore))
    k.empty("mount_magazine", (0, 0.113, 0.030))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 1.060, bore))
    k.empty("eject", (0.020, 0.030, 0.096))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.330, bore - 0.034))
    k.empty("eye", (0, -0.125, 0.1475))
    return k.export("guns")


# ---- Spark ---------------------------------------------------------------
def spark():
    k = Kit("volt_spark")
    bore = 0.068
    frame = [(-0.052, 0.050), (-0.040, 0.032), (0.060, 0.032), (0.066, 0.022), (0.106, 0.022), (0.118, 0.040), (0.118, 0.094), (0.110, 0.100), (-0.030, 0.100), (-0.052, 0.086)]
    holes = [[(-0.034, 0.050), (-0.004, 0.050), (-0.034, 0.078)], [(0.006, 0.050), (0.006, 0.088), (-0.028, 0.088)],
             [(0.016, 0.050), (0.048, 0.050), (0.016, 0.084)], [(0.058, 0.054), (0.058, 0.088), (0.028, 0.088)]]
    for s in (1, -1):
        k.plate(frame, 0.0042, "volt_black", 0.0009, x=s * 0.0138, holes=holes)
        for y, z in ((-0.044, 0.056), (-0.036, 0.092), (0.011, 0.094), (0.011, 0.041), (0.064, 0.094), (0.110, 0.088), (0.108, 0.034)):
            k.screw((s * 0.0159, y, z), 0.0024, s)
        k.box((s * 0.0163, 0.090, 0.068), (0.0010, 0.034, 0.030), "ink_pale", 0.0004)
        k.text("27", (s * 0.0170, 0.090, 0.068), 0.0230, "ink", s)
        k.box((s * 0.0163, 0.090, 0.0500), (0.0010, 0.034, 0.0026), "volt_red", 0)
    k.text("HALLORAN VOLT", (0.0161, 0.034, 0.0410), 0.0054, "ink_pale", 1, spacing=1.05)
    k.text("HALLORAN VOLT", (-0.0161, 0.034, 0.0410), 0.0054, "ink_pale", -1, spacing=1.05)
    k.box((0, 0.034, 0.0975), (0.0240, 0.152, 0.0045), "volt_alloy", 0.0009)
    k.box((0, 0.034, 0.0365), (0.0240, 0.146, 0.0080), "volt_alloy", 0.0009)
    k.box((0, -0.0455, 0.068), (0.0240, 0.011, 0.034), "volt_alloy", 0.0009)
    k.box((0, 0.090, 0.066), (0.0232, 0.050, 0.052), "volt_black", 0.0010)
    for i in range(11):
        k.box((0, -0.026 + i * 0.0125, 0.1014), (0.0170, 0.0066, 0.0042), "volt_alloy", 0.0007)
    for i, m in enumerate(("copper", "volt_black", "copper")):
        k.tube(-0.0108, 0.0108, 0.0088, m, (0, -0.022 + i * 0.030, 0.0600), rot=(0, 0, 90), sides=20)
        k.tube(-0.0113, 0.0113, 0.0036, "brass", (0, -0.022 + i * 0.030, 0.0600), rot=(0, 0, 90), sides=12)
    k.tube(-0.040, 0.070, 0.0045, "steel", (0, 0, 0.0830), sides=14)
    with k.node("bolt", (0, 0.030, 0.0830)):
        k.box((0, 0.030, 0.0825), (0.0190, 0.034, 0.0150), "volt_red", 0.0016)
        k.box((0.0165, 0.040, 0.0830), (0.0110, 0.008, 0.0060), "steel", 0.0012)
    trigger(k, 0.034, 0.033, 0.006, 0.018)
    k.sweep([(0, 0.012, 0.033), (0, 0.016, 0.010), (0, 0.032, 0.003), (0, 0.050, 0.007), (0, 0.060, 0.022), (0, 0.066, 0.028)], 0.0017, "volt_alloy", 8, flat=2.6)
    lever(k, (-0.0160, 0.000, 0.0405))
    k.plate([(0.062, 0.028), (0.108, 0.028), (0.106, 0.012), (0.062, 0.012)], 0.0270, "volt_alloy", 0.0014)
    with k.node("mag", (0, 0.084, 0.022)):
        k.plate([(0.0665, 0.026), (0.1020, 0.026), (0.1080, -0.076), (0.0725, -0.076)], 0.0190, "volt_black", 0.0026)
        for s in (1, -1):
            k.plate([(0.0755, 0.004), (0.0965, 0.004), (0.1010, -0.066), (0.0800, -0.066)], 0.0014, "copper", 0.0004, x=s * 0.0096)
            for i in range(7):
                k.box((s * 0.0103, 0.0870 + i * 0.00055, -0.002 - i * 0.0098), (0.0014, 0.0250, 0.0030), "volt_black", 0.0005)
        k.box((0, 0.0903, -0.0780), (0.0230, 0.0400, 0.0055), "volt_yellow", 0.0013)

    k.lathe([(0.114, 0), (0.114, 0.0255), (0.124, 0.0255), (0.127, 0.0220), (0.127, 0)], "volt_alloy", (0, 0, bore), sides=32)
    coils(k, 0.134, 0.238, 3, 0.0150, 0.0070, bore, 5)
    k.tube(0.120, 0.276, 0.0060, "dark_steel", (0, 0, bore), sides=18)
    k.lathe([(0.244, 0), (0.244, 0.0110), (0.254, 0.0110), (0.258, 0.0090), (0.258, 0)], "steel", (0, 0, bore), sides=28)
    ported(k, 0.257, 0.306, 0.0135, bore, 6, 2, 0.0048)
    with k.node("std_shroud", (0, 0.127, bore)):
        windowed(k, 0.127, 0.246, 0.0225, 0.0026, bore, 3, 0.0290, 0.0160, "volt_black", (0, 180, 90))
        k.box((0, 0.186, bore - 0.0225), (0.0140, 0.096, 0.0060), "volt_black", 0.0010)
        k.lathe_ring([(0.2375, 0.0238), (0.2375, 0.0246), (0.2425, 0.0246), (0.2425, 0.0238), (0.2375, 0.0238)], "volt_red", (0, 0, bore), sides=36)
        for s in (1, -1):
            cable(k, [(s * 0.010, 0.112, 0.092), (s * 0.0165, 0.134, bore + 0.0175), (s * 0.0165, 0.185, bore + 0.0170), (s * 0.0165, 0.232, bore + 0.0165)], 0.0018)
            for y in (0.150, 0.216):
                k.box((s * 0.0162, y, bore + 0.0172), (0.0055, 0.0042, 0.0055), "volt_yellow", 0.0008, rot=(0, s * 45, 0))
    with k.node("std_front_grip", (0, 0.186, bore - 0.0255)):
        k.plate([(0.160, bore - 0.0240), (0.214, bore - 0.0240), (0.224, bore - 0.0520), (0.214, bore - 0.0520), (0.196, bore - 0.0370), (0.160, bore - 0.0370)], 0.0190, "rubber", 0.0030, segments=3)
    with k.node("std_sight", (0, 0.036, 0.1035)):
        k.box((0, -0.018, 0.1055), (0.0190, 0.012, 0.0050), "volt_black", 0.0010)
        k.plate(rounded(-0.0200, 0.1065, -0.0160, 0.1230, 0.0016), 0.0150, "volt_black", 0.0007, cuts=[k.cut_tube(-0.03, 0.0, 0.0028, (0, 0, 0.1175), sides=20)])
        k.lathe_ring([(-0.0215, 0.0028), (-0.0215, 0.0040), (-0.0145, 0.0040), (-0.0145, 0.0028), (-0.0215, 0.0028)], "volt_yellow", (0, 0, 0.1175), sides=20)
        k.box((0, 0.088, 0.1055), (0.0190, 0.012, 0.0050), "volt_black", 0.0010)
        k.box((0, 0.088, 0.1125), (0.0022, 0.008, 0.0110), "volt_black", 0.0006)
        for s in (1, -1):
            k.plate([(0.082, 0.107), (0.094, 0.107), (0.092, 0.1205), (0.086, 0.1205)], 0.0022, "volt_black", 0.0006, x=s * 0.0070)
        k.box((0, 0.0838, 0.1172), (0.0018, 0.0010, 0.0018), "volt_yellow", 0)
    with k.node("std_handle", (0, 0, 0.028)):
        grip(k, 0.032, -0.058, 0.016, -0.018, 0.018, 0.0225)
    with k.node("std_stock", (0, -0.052, bore)):
        # Folding wire frame, bent from one rod.
        k.box((0, -0.0560, 0.068), (0.0230, 0.009, 0.036), "volt_black", 0.0014)
        k.tube(-0.013, 0.013, 0.0050, "steel", (0.0125, -0.0590, 0.068), rot=(90, 0, 0), sides=14)
        k.sweep([(0, -0.058, 0.0800)] + [(0, y, z) for y, z in arc(-0.148, 0.064, 0.016, 90, 180, 6) + arc(-0.155, 0.004, 0.009, 180, 300, 7)] + [(0, -0.058, 0.0560)],
                0.0040, "volt_alloy", 12, n=0)
        k.box((0, -0.1660, 0.034), (0.0200, 0.0080, 0.074), "rubber", 0.0030, segments=3)
        k.lathe([(-0.022, 0.0044), (-0.021, 0.0056), (0.021, 0.0056), (0.022, 0.0044)], "volt_red", (0, -0.108, 0.0800), sides=16)

    k.empty("mount_sight", (0, 0.036, 0.1035))
    k.empty("mount_shroud", (0, 0.127, bore))
    k.empty("mount_front_grip", (0, 0.186, bore - 0.0255))
    k.empty("mount_light", (0.0235, 0.205, bore), (0, 90, 0))
    k.empty("mount_stock", (0, -0.052, bore))
    k.empty("mount_magazine", (0, 0.084, 0.022))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.306, bore))
    k.empty("eject", (0.018, 0.040, 0.083))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.182, bore - 0.034))
    k.empty("eye", (0, -0.130, 0.1175))
    return k.export("guns")


# ---- Sprint --------------------------------------------------------------
def sprint():
    k = Kit("volt_sprint")
    bore = 0.054
    # Frame: a thin alloy spine; the slide is a cage round two coils.
    k.plate([(-0.046, 0.030), (-0.040, 0.020), (0.056, 0.020), (0.062, 0.026), (0.118, 0.028), (0.122, 0.034), (0.122, 0.039), (-0.046, 0.039)], 0.0210, "volt_alloy", 0.0012,
            holes=[slot(0.068, 0.084, 0.0325, 0.0050, 4), slot(0.090, 0.106, 0.0330, 0.0046, 4)])
    k.screws([(-0.032, 0.0295), (0.006, 0.0295), (0.050, 0.0295)], 0.0105, r=0.0021)
    coils(k, 0.030, 0.104, 3, 0.0088, 0.0044, bore, 5)
    k.tube(0.000, 0.124, 0.0040, "dark_steel", (0, 0, bore), sides=16)
    k.lathe([(0.108, 0), (0.108, 0.0072), (0.118, 0.0072), (0.118, 0)], "steel", (0, 0, bore), sides=24)
    ported(k, 0.1165, 0.1450, 0.0092, bore, 6, 1, 0.0040)
    with k.node("bolt", (0, 0.0, bore)):
        top = [(-0.055, 0.0395), (0.112, 0.0395), (0.117, 0.0440), (0.117, 0.0600), (0.106, 0.0690), (-0.040, 0.0690), (-0.055, 0.0590)]
        windows = [[(0.030 + i * 0.026, 0.0465), (0.052 + i * 0.026, 0.0465), (0.048 + i * 0.026, 0.0615), (0.034 + i * 0.026, 0.0615)] for i in range(3)]
        core = k.cut_box((0, 0.072, 0.0530), (0.0170, 0.100, 0.0215))
        k.plate(top, 0.0230, "volt_black", 0.0022, holes=windows, cuts=(core,))
        for i in range(6):
            for s in (1, -1):
                k.box((s * 0.0113, -0.046 + i * 0.0052, 0.0520), (0.0016, 0.0024, 0.0170), "volt_black", 0.0005, rot=(-16, 0, 0))
        for s in (1, -1):
            k.box((s * 0.0116, 0.0060, 0.0540), (0.0008, 0.026, 0.0190), "ink_pale", 0.0003)
            k.text("08", (s * 0.0122, 0.0060, 0.0540), 0.0165, "ink", s)
        k.box((0, 0.034, 0.0694), (0.0060, 0.140, 0.0014), "volt_red", 0.0004)
        k.box((0, -0.0554, 0.0520), (0.0100, 0.0020, 0.0100), "volt_red", 0.0006)
    with k.node("std_sight", (0, 0.030, 0.0700)):
        k.plate([(-0.046, 0.0690), (-0.034, 0.0690), (-0.036, 0.0765), (-0.044, 0.0765)], 0.0150, "steel", 0.0007, cuts=(k.cut_box((0, -0.040, 0.0755), (0.0040, 0.02, 0.0060)),))
        k.plate([(0.092, 0.0690), (0.106, 0.0690), (0.103, 0.0762), (0.098, 0.0762)], 0.0028, "steel", 0.0006)
        for s in (1, -1):
            k.box((s * 0.0048, -0.0452, 0.0737), (0.0016, 0.0008, 0.0016), "volt_yellow", 0)
        k.box((0, 0.0968, 0.0742), (0.0014, 0.0008, 0.0014), "volt_yellow", 0)
    trigger(k, 0.034, 0.021, 0.0055, 0.018)
    k.sweep([(0, 0.010, 0.021), (0, 0.014, 0.000), (0, 0.030, -0.006), (0, 0.048, -0.002), (0, 0.056, 0.012), (0, 0.059, 0.023)], 0.0016, "volt_alloy", 8, flat=2.4)
    lever(k, (-0.0105, -0.022, 0.0310), -1, 0.016)
    with k.node("std_handle", (0, 0, 0.018)):
        grip(k, 0.022, -0.060, 0.014, -0.024, 0.017, 0.0215, "volt_black", "volt_black", sides=False)
        for s in (1, -1):
            k.plate([(-0.020, 0.012), (0.008, 0.012), (-0.004, -0.046), (-0.032, -0.046)], 0.0030, "rubber", 0.0009, x=s * 0.0112)
            k.screw((s * 0.0126, -0.013, -0.017), 0.0024, s, mat="volt_yellow")
    with k.node("mag", (0, -0.006, 0.018)):
        k.plate([(-0.018, 0.018), (0.008, 0.018), (-0.0095, -0.066), (-0.0355, -0.066)], 0.0140, "copper", 0.0010)
        k.box((0, -0.0225, -0.0680), (0.0250, 0.0430, 0.0060), "volt_yellow", 0.0016)

    k.empty("mount_sight", (0, 0.030, 0.0693), parent="bolt")
    k.empty("mount_light", (0, 0.092, 0.0270), (0, 180, 0))
    k.empty("mount_magazine", (0, -0.006, 0.018))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.145, bore))
    k.empty("eject", (0.012, 0.020, 0.054))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (-0.012, 0.012, -0.014))
    k.empty("eye", (0, -0.350, 0.0762))
    return k.export("guns")


if __name__ == "__main__":
    for make in (long44, spark, sprint):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
