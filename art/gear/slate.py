"""The slate worn on the left forearm: screen, ball joint, and the cradle that is strapped to the arm.

Drawn in the slate's own space (client/ui/wrist/wrist_slate.gd): +X along the arm to the wrist, y off the arm, z to
the reader, the hinge at the origin. `at` turns that into this kit's axes. The arm's surface is RISE under the hinge
and BACK towards the reader, as crates/tl-foot/src/anim/animator.rs has it (SLATE_RISE, SLATE_BACK), and the wings
hang WING each side of that, as sleeve.rs has it.

Nodes: `lid` turns on the pin. `yoke` turns to the reader with it. `cradle`, `wing_far` and `wing_near` stay on the
arm. `buckle` is for each strap.
"""
import math

from kit import Kit, arc

RISE, BACK, WING = 0.017, 0.072, 0.023
SCREEN = (0.232, 0.145)
RIM, LOW = 0.007, 0.013
BODY, EDGE, METAL, RUB, HOT = "ostrell_dark", "ostrell_grey", "milled", "rubber", "dray_orange"
STAND = (90, 0, -90)   # the same, stood up to face the reader
FLAT = (0, -90, 0)       # a side-view outline [(y, z)] laid down: thickness goes up, z goes to -x


def at(x, y, z):
    return (x, -z, y)


def corners(x0, y0, x1, y1, r, n=5):
    return (arc(x1 - r, y0 + r, r, -90, 0, n) + arc(x1 - r, y1 - r, r, 0, 90, n)
            + arc(x0 + r, y1 - r, r, 90, 180, n) + arc(x0 + r, y0 + r, r, 180, 270, n))


def slab(k, outline, low, high, mat, bevel=0.0015, holes=(), segments=3):
    """Flat thing lying on the arm, from an outline [(x, z)...] seen from above, between two heights."""
    turned = [(-z, -x) for x, z in outline]
    return k.plate(turned, high - low, mat, bevel, holes=[[(-z, -x) for x, z in h] for h in holes],
                   at=(0, 0, (low + high) / 2), rot=FLAT, segments=segments)


def sheet(k, outline, back, front, mat, bevel=0.0015, holes=(), segments=3):
    """Flat thing in the plane of the screen, from an outline [(x, y)...] seen by the reader, between two depths."""
    turned = [(y, -x) for x, y in outline]
    # Lie it down, then stand it up: (x, y) to (x, 0, y).
    return k.plate(turned, front - back, mat, bevel, holes=[[(y, -x) for x, y in h] for h in holes],
                   at=(0, -(front + back) / 2, 0), rot=STAND, segments=segments)


def lid(k):
    w, h = SCREEN[0] / 2 + RIM, SCREEN[1] + RIM * 2
    top = LOW + h
    glass = corners(-SCREEN[0] / 2, LOW + RIM, SCREEN[0] / 2, LOW + RIM + SCREEN[1], 0.0015, 1)
    # A shallow case, with a frame that stands a little proud of the glass.
    sheet(k, corners(-w, LOW, w, top, 0.010), -0.0085, -0.0006, BODY, 0.0022)
    sheet(k, corners(-w, LOW, w, top, 0.010), -0.0012, 0.0026, EDGE, 0.0010, [glass])
    # Rubber corners, wrapped round the edge.
    for sx in (-1, 1):
        for y, sy in ((LOW, -1), (top, 1)):
            cx, cy = sx * w, y
            pts = [(cx + sx * 0.0016, cy + sy * 0.0016 - sy * 0.030), (cx + sx * 0.0016, cy + sy * 0.0016 - sy * 0.010)]
            pts += [(cx + sx * (0.0016 - 0.0100 * (1 - math.sin(a))), cy + sy * (0.0016 - 0.0100 * (1 - math.cos(a))))
                    for a in (math.pi / 2 * (1 - i / 5) for i in range(1, 5))]
            pts += [(cx + sx * 0.0016 - sx * 0.010, cy + sy * 0.0016), (cx + sx * 0.0016 - sx * 0.030, cy + sy * 0.0016),
                    (cx - sx * 0.028, cy - sy * 0.0042), (cx - sx * 0.0090, cy - sy * 0.0046), (cx - sx * 0.0046, cy - sy * 0.0090), (cx - sx * 0.0042, cy - sy * 0.028)]
            sheet(k, pts, -0.0100, 0.0036, RUB, 0.0012, segments=2)
    # Grips down both sides, ribbed for a gloved thumb.
    mid = (LOW + top) / 2
    for sx in (-1, 1):
        k.box(at(sx * (w + 0.0004), mid, -0.0034), (0.0034, 0.0076, 0.074), RUB, 0.0014)
        for i in range(9):
            k.box(at(sx * (w + 0.0020), mid - 0.030 + i * 0.0075, -0.0034), (0.0016, 0.0074, 0.0030), RUB, 0.0005)
    # Status lamp and two keys in the lower frame.
    k.box(at(-0.103, LOW + RIM * 0.52, 0.0026), (0.0070, 0.0010, 0.0018), "readout", 0.0003)
    for x in (0.090, 0.102):
        k.box(at(x, LOW + RIM * 0.52, 0.0028), (0.0090, 0.0014, 0.0030), BODY, 0.0005)
    # The back: a stiffening panel, ribs, screws and lettering.
    sheet(k, corners(-0.094, LOW + 0.020, 0.094, top - 0.020, 0.008), -0.0102, -0.0080, EDGE, 0.0010)
    for i in range(6):
        k.box(at(0, top - 0.034 - i * 0.0085, -0.0106), (0.120, 0.0022, 0.0032), BODY, 0.0008)
    for x in (-0.086, 0.086):
        for y in (LOW + 0.028, top - 0.028):
            k.lathe([(-0.0005, 0), (-0.0005, 0.0030), (0.0010, 0.0030), (0.0016, 0.0022), (0.0010, 0.0012), (0.0010, 0)], "steel", at(x, y, -0.0100), (0, 0, 0), 12)
    k.text("DRAY & SONS", at(0, LOW + 0.052, -0.0105), 0.0105, "ink_pale", rot=(90, 0, 180), spacing=1.08)
    k.text("FIELD SLATE", at(0, LOW + 0.038, -0.0105), 0.0062, "ink_pale", rot=(90, 0, 180), font="BarlowCondensed-SemiBold.ttf", spacing=1.1)
    # The foot: a knuckle on the pin with a web that spreads under the case.
    knuckle = [(-z, y) for y, z in arc(0, 0, 0.0076, 60, 300, 12)]
    k.plate(knuckle + [(0.0074, LOW + 0.004), (0.0022, LOW + 0.004)], 0.0290, EDGE, 0.0012, segments=2)
    web = [(-0.0145, 0.004), (0.0145, 0.004), (0.024, LOW + 0.006), (0.052, LOW + 0.018), (0.052, LOW + 0.024), (-0.052, LOW + 0.024), (-0.052, LOW + 0.018), (-0.024, LOW + 0.006)]
    sheet(k, web, -0.0120, -0.0074, EDGE, 0.0012, segments=2)
    for x in (-0.040, 0.040):
        k.lathe([(-0.0005, 0), (-0.0005, 0.0032), (0.0012, 0.0032), (0.0018, 0.0024), (0.0018, 0)], "steel", at(x, LOW + 0.0205, -0.0118), (0, 0, 0), 6)


def yoke(k):
    # Half a ball, two ears and the pin through them.
    ball = [(-0.0170 + 0.0170 * (1 - math.cos(math.radians(a))), 0.0170 * math.sin(math.radians(a))) for a in range(0, 71, 10)]
    k.lathe(ball + [(ball[-1][0] + 0.0008, 0)], METAL, at(0, 0, 0), (90, 0, 0), 32)
    for s in (-1, 1):
        ear = [(0.0088 * math.cos(a), 0.0088 * math.sin(a)) for a in (math.radians(v) for v in range(-20, 201, 20))]
        ear += [(-0.0100, -0.0118), (0.0100, -0.0118)]
        k.plate(ear, 0.0066, EDGE, 0.0012, x=s * 0.0190, segments=2)
        k.lathe([(0, 0), (0, 0.0056), (0.0016, 0.0056), (0.0026, 0.0046), (0.0026, 0.0024), (0.0016, 0.0020), (0.0016, 0)], METAL, (s * 0.0222, 0, 0), (0, 0, -90 * s), 20)
    slab(k, corners(-0.0226, -0.0104, 0.0226, 0.0104, 0.004), -0.0122, -0.0092, EDGE, 0.0010)
    k.tube(-0.0158, 0.0158, 0.0040, METAL, rot=(0, 0, 90))
    # The spring that lifts the lid.
    for s in (-1, 1):
        turns = [(s * 0.01555 + 0.0, 0.0072 * math.cos(t), 0.0072 * math.sin(t)) for t in (math.tau * i / 14 for i in range(14))]
        k.sweep(turns, 0.0009, "steel", 6, closed=True, n=0)


def cradle(k):
    far, near = BACK - WING, BACK + WING
    top = -0.0080
    # Bed on the arm: a rubber pad that gives, then a hard plate.
    slab(k, corners(-0.071, far - 0.001, 0.071, near + 0.001, 0.007), -RISE - 0.012, -RISE + 0.0025, RUB, 0.0015)
    slab(k, corners(-0.074, far - 0.003, 0.074, near + 0.003, 0.009), -RISE + 0.0020, top - 0.0006, BODY, 0.0024)
    slab(k, corners(-0.064, far + 0.006, 0.064, near - 0.004, 0.005), top - 0.0012, top + 0.0006, EDGE, 0.0007)
    # Rubber feet that the shut lid rests on.
    for x in (-0.052, 0.052):
        slab(k, corners(x - 0.008, BACK - 0.012, x + 0.008, BACK + 0.012, 0.004), top, top + 0.0030, RUB, 0.0010)
    # The arm that carries the ball out past the edge of the sleeve: broad where it starts, round at the joint.
    out = [(-0.050, far + 0.010), (-0.047, far - 0.012)] + [(0.0275 * math.cos(math.radians(a)), 0.0275 * math.sin(math.radians(a))) for a in range(200, 341, 14)] + [(0.047, far - 0.012), (0.050, far + 0.010)]
    slab(k, out, -0.0265, -0.0150, BODY, 0.0030)
    # Ribs along it, down on to the bed.
    for x, x2 in ((-0.040, -0.021), (0.040, 0.021)):
        k.sweep([at(x, -0.0105, far + 0.004), at((x * 0.8 + x2 * 0.2), -0.0135, far - 0.012), at(x2, -0.0148, 0.012)], 0.0032, EDGE, 10, flat=1.0)
    # The socket.
    k.lathe_ring([(-0.0170, 0.0152), (-0.0170, 0.0225), (-0.0128, 0.0225), (-0.0112, 0.0208), (-0.0112, 0.0150), (-0.0170, 0.0152)], METAL, rot=(90, 0, 0), sides=40)
    k.lathe_ring([(-0.0160, 0.0220), (-0.0160, 0.0240), (-0.0140, 0.0240), (-0.0140, 0.0220), (-0.0160, 0.0220)], RUB, rot=(90, 0, 0), sides=40)
    k.lathe([(-0.0290, 0), (-0.0290, 0.0165), (-0.0265, 0.0185), (-0.0240, 0.0185), (-0.0240, 0)], EDGE, rot=(90, 0, 0), sides=32)
    # Release lever at the wrist end, ribbed for a thumb.
    slab(k, corners(0.036, far - 0.030, 0.052, far - 0.004, 0.004), -0.0235, -0.0125, BODY, 0.0016)
    slab(k, corners(0.0375, far - 0.034, 0.0505, far - 0.007, 0.0045), -0.0128, -0.0088, HOT, 0.0014)
    for i in range(4):
        k.box(at(0.044, -0.0086, far - 0.029 + i * 0.0042), (0.0092, 0.0018, 0.0016), HOT, 0.0005)
    k.tube(-0.0095, 0.0095, 0.0022, "steel", at(0.044, -0.0118, far - 0.0055), rot=(0, 0, 90), sides=14)
    # Hinges for the wings, and screws in the bed.
    for z in (far, near):
        for x in (-0.030, 0.030):
            k.tube(-0.012, 0.012, 0.0030, METAL, at(x, -RISE + 0.0010, z), rot=(0, 0, 90), sides=16)
    for x in (-0.068, 0.068):
        for z in (far + 0.004, near - 0.004):
            k.lathe([(-0.001, 0), (-0.001, 0.0030), (0.0010, 0.0030), (0.0016, 0.0022), (0.0010, 0.0012), (0.0010, 0)], "steel", at(x, top - 0.0006, z), (90, 0, 0), 12)


def wing(k, side):
    """Drawn lying level. Turns about the edge of the bed, down on to the arm."""
    a, b = BACK + side * (WING + 0.0010), BACK + side * (WING + 0.0400)
    lo, hi = min(a, b), max(a, b)
    slab(k, corners(-0.066, lo, 0.066, hi - 0.001, 0.006), -RISE - 0.0090, -RISE + 0.0040, RUB, 0.0014)
    # Cut away between the straps, so that it is two broad fingers on a common root.
    r = BACK + side * (WING + 0.0170)
    shape = [(-0.072, a), (0.072, a), (0.072, b - side * 0.008), (0.066, b), (0.044, b), (0.036, r + side * 0.007), (0.029, r), (-0.029, r), (-0.036, r + side * 0.007), (-0.044, b), (-0.066, b), (-0.072, b - side * 0.008)]
    slab(k, shape, -RISE + 0.0008, -RISE + 0.0058, BODY, 0.0020)
    for x in (-0.055, 0.055):
        slab(k, corners(x - 0.0125, min(r - side * 0.010, b - side * 0.012), x + 0.0125, max(r - side * 0.010, b - side * 0.012), 0.003), -RISE + 0.0052, -RISE + 0.0070, EDGE, 0.0007)
        # The bar that the strap goes round, let into the end.
        z = b - side * 0.0030
        k.box(at(x, -RISE + 0.0020, z), (0.0330, 0.0058, 0.0092), METAL, 0.0018, segments=3)


def buckle(k):
    """Origin on the strap's outside, y off it, x across it."""
    slab(k, corners(-0.0175, -0.0125, 0.0175, 0.0125, 0.004), -0.0006, 0.0036, EDGE, 0.0012)
    slab(k, corners(-0.0120, -0.0165, 0.0120, 0.0060, 0.003), 0.0030, 0.0060, METAL, 0.0010)
    for i in range(3):
        k.box(at(0, 0.0062, -0.0135 + i * 0.0032), (0.018, 0.0012, 0.0012), METAL, 0.0004)
    k.tube(-0.0165, 0.0165, 0.0022, "steel", at(0, 0.0034, 0.0085), rot=(0, 0, 90), sides=12)


def build():
    k = Kit("slate")
    with k.node("lid"):
        lid(k)
    with k.node("yoke"):
        yoke(k)
    with k.node("cradle"):
        cradle(k)
    for name, side in (("wing_far", -1), ("wing_near", 1)):
        with k.node(name, at(0, -RISE, BACK + side * WING)):
            wing(k, side)
    with k.node("buckle"):
        buckle(k)
    return k.export("tool")


if __name__ == "__main__":
    build()
