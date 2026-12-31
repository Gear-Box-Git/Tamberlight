"""The Dray & Sons hand tool (GUN-014): one body and a turning drum of six heads.

Origin is the middle of the grip. `drum` turns about its own Y axis: -60 degrees a step in
Blender (+60 about Godot's Z) brings the next head to the top, in the order of data/gear/tool.ron.
"""
import math

from kit import Kit, arc, rounded, smooth

AXIS = 0.082     # height of the working line above the grip
DRUM_Z = 0.046   # height of the drum's own axle
RING = AXIS - DRUM_Z


def build():
    k = Kit("dray_hand_tool")
    # Housing: a soft pale shell in two halves with a green waist, like the ship.
    shell = ([(-0.082, 0.058)] + arc(-0.062, 0.098, 0.020, 180, 90) + arc(0.088, 0.106, 0.012, 90, 0)
             + [(0.100, 0.030)] + arc(0.092, 0.022, 0.008, 0, -90) + [(0.030, 0.014), (-0.030, 0.012), (-0.060, 0.024)])
    k.plate(shell, 0.056, "dray_white", 0.007, segments=4)
    k.plate(rounded(-0.074, 0.046, 0.0985, 0.062, 0.003), 0.0584, "dray_green", 0.0012)
    k.plate([(-0.070, 0.0445), (0.0985, 0.0445), (0.0985, 0.0458), (-0.070, 0.0458)], 0.0572, "ink", 0)
    k.box((0, 0.012, 0.1175), (0.016, 0.115, 0.004), "dray_grey", 0.0012)
    for i in range(7):
        k.box((0, -0.030 + i * 0.014, 0.1205), (0.0165, 0.006, 0.004), "dray_grey", 0.0008)
    k.empty("mount_light", (0, 0.05, 0.1225))
    k.screws([(-0.060, 0.034), (0.088, 0.034), (-0.055, 0.100), (0.088, 0.100)], 0.0282, r=0.0032)
    for i in range(6):  # cooling slots cut as dark insets
        for s in (1, -1):
            k.box((s * 0.0278, -0.046 + i * 0.007, 0.080), (0.0012, 0.0032, 0.022), "bore", 0.0004, rot=(18, 0, 0))
    k.text("DRAY & SONS", (0.0294, 0.030, 0.054), 0.0100, "dray_white", 1, spacing=1.08)
    k.text("DRAY & SONS", (-0.0294, 0.030, 0.054), 0.0100, "dray_white", -1, spacing=1.08)
    k.text("117", (0.0283, 0.062, 0.088), 0.016, "dray_green", 1)
    k.text("Keep fingers clear of drum", (0.0283, 0.062, 0.0755), 0.0052, "ink", 1, font="BarlowCondensed-SemiBold.ttf")

    # Handle, leaning back, with a rubber sleeve and ribs under the fingers.
    grip = smooth([(-0.026, 0.020), (0.018, 0.020), (0.014, -0.018), (0.008, -0.052), (0.004, -0.078),
                   (-0.044, -0.078), (-0.044, -0.050), (-0.036, -0.016)], 4, closed=True)
    k.plate(grip, 0.034, "rubber", 0.009, segments=4)
    for i in range(7):
        t = i / 6
        k.sweep([(-0.0145, 0.0145 - 0.0115 * t, -0.012 - 0.056 * t), (0, 0.0195 - 0.0125 * t, -0.013 - 0.056 * t),
                 (0.0145, 0.0145 - 0.0115 * t, -0.012 - 0.056 * t)], 0.0016, "rubber", 6)
    for s in (1, -1):
        for i in range(5):
            k.box((s * 0.0172, -0.016 - i * 0.0028, -0.014 - i * 0.011), (0.0016, 0.024, 0.0026), "rubber", 0.0006, rot=(14, 0, 0))
    # Battery foot, slides out backwards.
    with k.node("cell", (0, -0.02, -0.092)):
        k.plate(rounded(-0.062, -0.116, 0.026, -0.080, 0.008), 0.050, "dray_grey", 0.004, segments=3)
        k.box((0, -0.018, -0.0985), (0.0515, 0.050, 0.010), "dray_orange", 0.001)
        for i in range(4):
            k.box((0.0262, -0.036 + i * 0.010, -0.0985), (0.0012, 0.006, 0.004), "readout", 0.0003)
        k.box((0, -0.063, -0.096), (0.022, 0.006, 0.014), "dark_steel", 0.0015)
    # Guard and trigger.
    k.sweep([(0, 0.016, -0.034), (0, 0.045, -0.036), (0, 0.066, -0.022), (0, 0.068, 0.016)], 0.0042, "dray_grey", 10, flat=1.7)
    with k.node("trigger", (0, 0.034, 0.012)):
        k.plate(smooth([(0.028, 0.016), (0.040, 0.016), (0.039, -0.004), (0.043, -0.022), (0.036, -0.021), (0.030, -0.004)], 3, closed=True),
                0.010, "dray_orange", 0.0015)
    # Screen at the back, tilted to the user's eye, with a hood.
    k.box((0, -0.0805, 0.089), (0.046, 0.010, 0.044), "dray_grey", 0.003, rot=(-14, 0, 0))
    k.box((0, -0.0858, 0.0905), (0.038, 0.0018, 0.034), "screen", 0.0006, rot=(-14, 0, 0))
    k.box((0, -0.0868, 0.101), (0.026, 0.0012, 0.0022), "readout", 0, rot=(-14, 0, 0))
    k.box((-0.006, -0.0852, 0.094), (0.014, 0.0012, 0.0016), "readout", 0, rot=(-14, 0, 0))
    k.box((0, -0.0815, 0.1135), (0.046, 0.022, 0.0035), "dray_grey", 0.0012, rot=(-8, 0, 0))
    k.empty("screen", (0, -0.0875, 0.0905), (-14, 0, 0))
    # Head lever on the left, under the thumb.
    with k.node("mode_lever", (-0.029, -0.036, 0.036)):
        k.tube(0, 0.005, 0.009, "steel", (-0.028, -0.036, 0.036), rot=(0, 0, 90))
        k.box((-0.0335, -0.028, 0.040), (0.004, 0.026, 0.007), "dray_orange", 0.0015, rot=(16, 0, 0))
    # Patch cartridge window on the left.
    k.box((-0.0282, 0.060, 0.090), (0.002, 0.050, 0.022), "dark_steel", 0.001)
    for i in range(4):
        k.tube(-0.010, 0.010, 0.0042, "dray_orange", (-0.0275, 0.042 + i * 0.012, 0.090), rot=(90, 0, 0), sides=12)
    # Wrist loop.
    k.tube(-0.012, 0.012, 0.0035, "steel", (0, -0.058, -0.118), rot=(0, 0, 90), sides=12)
    k.sweep([(-0.006, -0.058, -0.116), (-0.008, -0.074, -0.150), (-0.004, -0.088, -0.182), (0.002, -0.074, -0.200),
             (0.006, -0.056, -0.180), (0.007, -0.052, -0.148), (0.006, -0.058, -0.116)], 0.0020, "cord", 8, flat=2.4)

    # Drum: a yoke at each end carries the axle, open at the top where the working head sits.
    k.box((0, 0.128, 0.018), (0.026, 0.060, 0.012), "dray_grey", 0.003)
    k.box((0, 0.156, 0.030), (0.026, 0.008, 0.030), "dray_grey", 0.002)
    k.tube(0.098, 0.162, 0.006, "steel", (0, 0, DRUM_Z))
    k.tube(0.0975, 0.1035, 0.050, "dark_steel", (0, 0, DRUM_Z), sides=36)
    with k.node("drum", (0, 0.105, DRUM_Z)):
        k.tube(0.1045, 0.124, 0.051, "dray_white", (0, 0, DRUM_Z), sides=36, edge=0.003)
        k.lathe_ring([(0.110, 0.0505), (0.110, 0.0518), (0.1165, 0.0518), (0.1165, 0.0505), (0.110, 0.0505)], "dray_green", (0, 0, DRUM_Z), sides=36)
        for i, head in enumerate((beam, patch, scan, cutter, drill, med)):
            a = math.radians(90 - 60 * i)
            head(k, RING * math.cos(a), DRUM_Z + RING * math.sin(a), 60 * i)
            k.empty(f"head_{i}", (RING * math.cos(a), 0.180, DRUM_Z + RING * math.sin(a)))
        for i in range(6):
            a = math.radians(60 - 60 * i)
            k.tube(0.124, 0.1262, 0.004, "steel", (0.040 * math.cos(a), 0, DRUM_Z + 0.040 * math.sin(a)), sides=6)
    k.empty("nozzle", (0, 0.200, AXIS))
    k.empty("hand_right", (0, -0.012, -0.022))
    k.empty("hand_left", (0, 0.060, 0.012))
    k.empty("screen_eye", (0, -0.30, 0.16))
    return k.export("tool")


def socket(k, x, z, mat="dark_steel", r=0.0165):
    k.tube(0.124, 0.132, r, mat, (x, 0, z), sides=24)


def beam(k, x, z, turn):
    """Three curved fingers round a pale lens."""
    socket(k, x, z)
    k.tube(0.130, 0.150, 0.011, "dray_white", (x, 0, z))
    k.lathe([(0.150, 0.010), (0.155, 0.0075), (0.157, 0)], "readout", (x, 0, z))
    for i in range(3):
        a = math.radians(turn * -1 + 90 + 120 * i)
        c, s = math.cos(a), math.sin(a)
        k.sweep([(x + r * c, y, z + r * s) for y, r in ((0.130, 0.013), (0.150, 0.0165), (0.172, 0.015), (0.190, 0.009))],
                0.0026, "steel", 8, radii=(1.2, 1, 0.6))


def patch(k, x, z, turn):
    """Broad roller and a glue nozzle."""
    socket(k, x, z)
    k.lathe([(0.130, 0.013), (0.150, 0.013), (0.166, 0.006), (0.176, 0.0045), (0.176, 0.003), (0.170, 0)], "dray_orange", (x, 0, z))
    k.tube(0.176, 0.184, 0.003, "steel", (x, 0, z), inner=0.0018, depth=0.005, sides=12)


def scan(k, x, z, turn):
    """Wide dark window behind a hood."""
    socket(k, x, z)
    k.lathe([(0.130, 0.011), (0.140, 0.011), (0.156, 0.0165), (0.170, 0.0165), (0.170, 0.0145), (0.158, 0.0135), (0.158, 0)], "dray_grey", (x, 0, z))
    k.lathe([(0.1585, 0.0132), (0.163, 0.009), (0.1645, 0)], "visor_blue", (x, 0, z))


def cutter(k, x, z, turn):
    """Copper tip in a ceramic cup, already heat stained."""
    socket(k, x, z)
    k.tube(0.130, 0.152, 0.0125, "steel", (x, 0, z), cuts=())
    for i in range(3):
        k.tube(0.134 + i * 0.006, 0.137 + i * 0.006, 0.0140, "dark_steel", (x, 0, z))
    k.lathe([(0.152, 0.0095), (0.168, 0.008), (0.180, 0.0045), (0.180, 0.002), (0.174, 0)], "heat_tint", (x, 0, z))


def drill(k, x, z, turn):
    """Chuck and a short fluted bit."""
    socket(k, x, z)
    k.lathe([(0.130, 0.012), (0.146, 0.013), (0.154, 0.009), (0.156, 0)], "steel", (x, 0, z), sides=12)
    k.lathe([(0.154, 0.004), (0.184, 0.004), (0.192, 0)], "dark_steel", (x, 0, z), sides=12)
    turns = [(x + 0.0042 * math.cos(t * 1.1), 0.156 + t * 0.0011, z + 0.0042 * math.sin(t * 1.1)) for t in range(27)]
    k.sweep(turns, 0.0014, "steel", 6, n=0)


def med(k, x, z, turn):
    """Soft white cone with a green ring."""
    socket(k, x, z, "dray_white")
    k.lathe([(0.130, 0.0135), (0.148, 0.0125), (0.162, 0.010), (0.170, 0.008), (0.172, 0.006), (0.168, 0)], "dray_white", (x, 0, z))
    k.lathe_ring([(0.146, 0.0125), (0.146, 0.0136), (0.151, 0.0132), (0.151, 0.0120), (0.146, 0.0125)], "dray_green", (x, 0, z))
    k.lathe([(0.1685, 0.0055), (0.170, 0)], "readout", (x, 0, z), sides=16)


if __name__ == "__main__":
    build()
