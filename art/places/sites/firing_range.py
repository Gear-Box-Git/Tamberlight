"""The gunsmith's firing range: four lanes of a hundred metres in a long shed in the gorge behind Vantry's street.

Whoever shoots stands at z = 0 and looks along -Z. Lane n is at x = LANES[n - 1]. The paper hangs from the rail over
each lane, and the lane's screen is on its left: client/fight/firing_range.gd draws and moves both.
"""
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.gun_range import KIT
from ..kits.station import KIT as STATION

LANES = (-3.6, -1.2, 1.2, 3.6)
WIDE, HIGH, BACK, FAR = 5.0, 3.3, 7.0, -102.5
RAIL = 2.62  # height of the rails that the paper runs on
MARKS = (5, 10, 25, 50, 100)
T = 0.3

def shell(p):
    m = Mesh()
    long, mid = BACK - FAR, (BACK + FAR) / 2
    # The ground slopes, so the walls go well down into it.
    m.box("concrete", (2 * WIDE + 2 * T, 0.3, long + 2 * T), (0, -0.15, mid), bevel=0, solid=True)
    m.box("concrete", (2 * WIDE + 2 * T, 3.0, long + 2 * T), (0, -1.8, mid), bevel=0, solid=True, color=0.8)
    for s in (-1, 1):
        m.box("plaster", (T, HIGH + 0.4, long + 2 * T), (s * (WIDE + T / 2), (HIGH + 0.4) / 2, mid), bevel=0, solid=True)
        for i in range(0, 110, 11):
            m.box("concrete", (0.34, HIGH + 0.5, 0.5), (s * (WIDE + T + 0.17), (HIGH + 0.5) / 2, BACK - 1.0 - i), bevel=0.02)
    for z in (BACK + T / 2, FAR - T / 2):
        m.box("plaster", (2 * WIDE, HIGH + 0.4, T), (0, (HIGH + 0.4) / 2, z), bevel=0, solid=True)
    m.box("concrete", (2 * WIDE + 2 * T, 0.2, long + 2 * T), (0, HIGH + 0.1, mid), bevel=0, solid=True, color=0.75)
    m.box("plate_rust", (2 * WIDE + 1.2, 0.08, long + 1.2), (0, HIGH + 0.45, mid), bevel=0.02)
    for i in range(8):
        m.box("steel_dark", (1.0, 0.5, 1.4), (-2.5 if i % 2 else 2.5, HIGH + 0.72, -8 - i * 12.0), bevel=0.04)
    p.own_mesh("shell", m, indoors=True)

    m = Mesh()
    # The lobby: boards to the waist, pale plaster above.
    for s in (-1, 1):
        m.box("timber", (0.03, 1.1, BACK - 1.0), (s * (WIDE - 0.015), 0.55, (BACK + 1.0) / 2), bevel=0.004)
        m.box("timber_dark", (0.05, 0.06, BACK - 1.0), (s * (WIDE - 0.025), 1.12, (BACK + 1.0) / 2), bevel=0.01)
    m.box("timber", (2 * WIDE, 1.1, 0.03), (0, 0.55, BACK - 0.015), bevel=0.004)
    m.box("timber_dark", (2 * WIDE, 0.06, 0.05), (0, 1.12, BACK - 0.025), bevel=0.01)
    m.box("rubber", (2 * WIDE - 0.1, 0.012, 1.5), (0, 0.006, 0.35), bevel=0, color=0.5)
    m.box("yellow", (2 * WIDE - 0.1, 0.004, 0.08), (0, 0.004, 1.3), bevel=0)
    # Lines and numbers at each distance.
    for d in MARKS:
        z = -float(d)
        m.box("yellow" if d != 100 else "red", (2 * WIDE - 0.3, 0.004, 0.07), (0, 0.003, z), bevel=0)
        for s in (-1, 1):
            m.box("black", (0.02, 0.56, 1.1), (s * (WIDE - 0.14), 2.3, z), bevel=0.004)
            m.text("paint_white", str(d), 0.4, (s * (WIDE - 0.152), 2.1, z), ry(-90 * s), depth=0.004)
    for s in (-1, 1):
        m.box("cloth", (0.06, 0.28, 103.0), (s * (WIDE - 0.03), HIGH - 0.13, 1.0 - 51.5), bevel=0, color=0.3)
        # Felt behind the foam, or the pale wall shines through the joins.
        m.box("cloth", (0.012, 3.1, 24.0), (s * (WIDE - 0.006), 1.55, 1.0 - 12.0), bevel=0, color=0.12)
    # Rails, with a wheel at each end.
    for x in LANES:
        m.beam("steel", (x, RAIL, -0.6), (x, RAIL, -100.6), 0.05, 0.035)
        for z in (-0.7, -100.7):
            m.cyl("steel_dark", 0.07, 0.03, (x, RAIL + 0.01, z), rz(90), seg=14)
        for i in range(26):
            z = -1.0 - i * 3.96
            m.box("steel_dark", (0.02, HIGH - RAIL, 0.02), (x, (HIGH + RAIL) / 2, z), bevel=0)
    # Plates under the roof that stop a shot which goes high.
    for i in range(1, 9):
        z = -12.0 * i + 4
        m.box("steel_dark", (2 * WIDE - 0.1, 0.03, 0.75), (0, HIGH - 0.27, z), rx(48), bevel=0, color=0.7)
    # Where the shots end: a bank of rubber crumb under leaning plates.
    m.box("rubber", (2 * WIDE, 0.25, 4.4), (0, 0.95, FAR + 1.1), rx(44), bevel=0, color=0.42, solid=True)
    for i in range(5):
        m.box("steel_dark", (2 * WIDE, 0.05, 0.9), (0, 2.1 + i * 0.3, FAR + 0.5), rx(-38), bevel=0.01, color=0.75)
    for x in (-2.4, 0.0, 2.4):
        m.box("steel", (0.06, HIGH, 0.12), (x, HIGH / 2, FAR + 0.95), bevel=0.01)
    p.own_mesh("lanes", m)

    m = Mesh()
    # The way out.
    m.box("timber_dark", (1.3, 2.35, 0.1), (0, 1.175, BACK - 0.05), bevel=0.02)
    m.box("teal", (1.06, 2.2, 0.06), (0, 1.1, BACK - 0.11), bevel=0.02, color=0.8)
    m.box("glass_dark", (0.5, 0.6, 0.02), (0, 1.6, BACK - 0.14), bevel=0.01)
    m.rod("steel_bright", (0.4, 0.95, BACK - 0.19), (0.4, 1.25, BACK - 0.19), 0.014, caps=True)
    for y in (1.0, 1.2):  # the handle's feet
        m.rod("steel_bright", (0.4, y, BACK - 0.19), (0.4, y, BACK - 0.138), 0.01)
    m.box("steel_dark", (1.0, 0.24, 0.004), (0, 0.16, BACK - 0.1415), bevel=0.001)
    m.box("sign_green", (0.9, 0.24, 0.05), (0, 2.58, BACK - 0.05), bevel=0.01)
    m.text("paint_white", "GUN SHOP", 0.13, (0, 2.515, BACK - 0.075), ry(180))
    m.box("white", (1.5, 1.0, 0.03), (-2.9, 1.85, BACK - 0.03), bevel=0.006, color=0.92)
    for i, line in enumerate(("ON THE RANGE", "Point it down the lane.", "Finger off until you aim.", "Nobody past the counter.", "Cases go in the tray.")):
        m.text("black" if i else "red", line, 0.13 if i == 0 else 0.085, (-2.9, 2.18 - i * 0.165 - (0.02 if i else 0), BACK - 0.048), ry(180), depth=0.002)
    m.box("timber_dark", (2.2, 0.12, 0.04), (2.9, 1.75, BACK - 0.03), bevel=0.01)
    for i, x in enumerate(LANES):
        m.box("black", (0.44, 0.44, 0.03), (x, 2.84, -1.02), bevel=0.02)
        m.text("yellow", str(i + 1), 0.32, (x, 2.68, -1.005), depth=0.004)
    p.own_mesh("lobby", m)


def build():
    p = Place("firing_range", [STATION, KIT])
    shell(p)
    for s in (-1, 1):
        # Foam where the noise starts, boards after that.
        for k in range(24):
            for row in range(3):
                p.put("fr_foam", (s * WIDE, 0.05 + row, 0.5 - k), -90 * s, solid=False)
        for k in range(40):
            p.put("fr_slats", (s * WIDE, 0.05, -24.0 - k * 2), -90 * s, solid=False, tint=(0.9, 0.9, 0.9) if k % 3 else None)
    for i in range(5):
        p.put("fr_divider", (-4.8 + i * 2.4, 0, 0))
    for x in LANES:
        p.put("fr_counter", (x, 0, 0))
        p.put("fr_screen", (x - 0.69, 1.56, -1.02), 32, solid=False)
        p.put("fr_lamp", (x, 2.95, -0.2), solid=False)
    for i in range(2):
        p.put("fr_lamp", (-2.5 + i * 5, 3.0, 4.2), solid=False)
        p.light((-2.5 + i * 5, 2.6, 4.2), "#FFE2B8", 5.0, 8.0)
    for x in (-2.4, 2.4):
        p.light((x, 2.7, 0.4), "#FFEBCB", 5.0, 7.0, shadow=True, far=25.0)
    for i in range(9):
        z = -6.0 - 12.0 * i
        for x in (-2.4, 2.4):
            p.put("fr_lamp", (x, HIGH - 0.05, z), solid=False)
        p.light((0, 2.9, z), "#FFF0D8", 7.0, 12.0, far=140.0)
    p.light((0, 2.6, -98.0), "#FFF6E6", 9.0, 10.0, far=160.0)
    p.put("pr_bench", (-3.6, 0, 6.3), 180)
    p.put("pr_workbench", (3.3, 0, 6.35), 180)
    p.put("pr_locker", (4.55, 0, 3.4), -90)
    p.put("pr_locker", (4.55, 0, 4.2), -90)
    for i in range(6):
        p.put("fr_ears", (2.0 + i * 0.36, 1.75, BACK - 0.05), 180, solid=False)
    p.spawn("arrive_1", (0, 0.02, 4.6), 0)
    for i, x in enumerate(LANES):
        p.spawn(f"lane_{i + 1}", (x, 0.02, -0.02), 0)
        p.point(f"term_lane_{i + 1}", "terminal", (x, 0, -0.4), 1.1, label="Lane")
    p.point("way_shop", "terminal", (0, 0, BACK - 0.3), 1.6, yaw=180.0, label="Gun shop")
    p.volume("interior_range", "interior", (0, HIGH / 2, (BACK + FAR) / 2), (2 * WIDE, HIGH, BACK - FAR))
    p.probe((0, 1.6, 2.5), (2 * WIDE, HIGH, 9.0), ambient="#8C8272", energy=2.0)
    p.probe((0, 1.6, -52), (2 * WIDE, HIGH, 100.0), ambient="#7C776C", energy=1.9)
    p.view("lobby", (3.4, 1.7, 5.6), (-1.5, 1.3, -3.0), 74)
    p.view("lane", (-1.2, 1.68, 0.1), (-1.2, 1.5, -20.0), 74)
    p.view("down", (0.0, 1.6, -60.0), (0, 1.4, -102.0), 60)
    p.view("outside", (22.0, 9.0, 24.0), (0, 1, -20.0), 65)
    return p
