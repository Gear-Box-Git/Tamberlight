"""The lamp clamped to the neck ring of every suit: it stays on the suit when the helmet comes off.

Drawn in the space of client/gear/suit_lamp_fitting.gd: -z forwards, y up, +x away from the neck, the outer edge of the
ring at the origin. `at` turns that into this kit's axes.

Nodes: `lamp` is all of it. `lens` is the glass by itself, lit or dark.
"""
from kit import Kit

BODY, EDGE, METAL, RUB, HOT = "ostrell_dark", "ostrell_grey", "milled", "rubber", "dray_orange"
OUT, DROP, R = 0.027, -0.003, 0.0165       # the middle of the barrel from the ring's edge, and how thick it is
BACK, FRONT = -0.020, 0.030                # its two ends, forwards


def at(x, y, z):
    return (x, -z, y)


def build():
    k = Kit("suit_lamp")
    mid = at(OUT, DROP, 0)
    with k.node("lamp"):
        # A clamp over the edge of the ring, with its screw.
        k.box(at(0.001, 0.0075, 0), (0.0190, 0.0240, 0.0040), EDGE, 0.0012)
        k.box(at(0.001, -0.0085, 0), (0.0190, 0.0240, 0.0040), EDGE, 0.0012)
        k.box(at(0.0085, -0.0005, 0), (0.0060, 0.0240, 0.0190), EDGE, 0.0014)
        k.lathe([(0, 0), (0, 0.0042), (0.0030, 0.0042), (0.0038, 0.0034), (0.0038, 0)], METAL, at(-0.001, 0.0092, 0), (90, 0, 0), 12)
        # Two bands hold the barrel.
        for y in (-0.0085, 0.0070):
            k.lathe_ring([(y, R - 0.0006), (y, R + 0.0018), (y + 0.0044, R + 0.0018), (y + 0.0044, R - 0.0006), (y, R - 0.0006)], METAL, mid, sides=28)
        # The barrel: a rubber cap and switch behind, cooling fins, and a hood round the glass.
        k.lathe([(BACK - 0.0065, 0), (BACK - 0.0065, 0.0066), (BACK - 0.0050, 0.0078), (BACK, 0.0078), (BACK, 0)], HOT, mid, sides=20)
        k.lathe([(BACK - 0.0015, 0), (BACK - 0.0015, R - 0.0050), (BACK + 0.0020, R - 0.0010), (BACK + 0.0100, R - 0.0006), (BACK + 0.0100, 0)], RUB, mid, sides=28)
        k.lathe([(BACK + 0.0090, 0), (BACK + 0.0090, R), (0.0130, R), (0.0130, 0)], BODY, mid, sides=28)
        for i in range(3):
            y = 0.0128 + i * 0.0027
            k.lathe([(y, 0), (y, R + 0.0012), (y + 0.0013, R + 0.0012), (y + 0.0013, 0)], BODY, mid, sides=28)
        k.lathe([(0.0125, 0), (0.0125, R - 0.0022), (0.0210, R - 0.0022), (0.0210, 0)], BODY, mid, sides=28)
        k.lathe_ring([(0.0205, R - 0.0040), (0.0205, R + 0.0020), (FRONT - 0.0010, R + 0.0034), (FRONT, R + 0.0026), (FRONT, R + 0.0006),
                      (0.0250, R - 0.0008), (0.0250, R - 0.0040), (0.0205, R - 0.0040)], EDGE, mid, sides=32)
        # Its lead runs back along the barrel and down to the suit.
        k.sweep([at(OUT - 0.004, DROP - 0.006, 0.0195), at(OUT - 0.006, DROP - 0.011, 0.0280), at(OUT - 0.012, DROP - 0.021, 0.0300),
                 at(OUT - 0.022, DROP - 0.033, 0.0240), at(OUT - 0.031, DROP - 0.045, 0.0160)], 0.0022, RUB, 8)
    with k.node("lens"):
        k.lathe([(0.0235, 0), (0.0235, R - 0.0008), (0.0252, R - 0.0010), (0.0268, (R - 0.001) * 0.6), (0.0272, 0)], "glass", mid, sides=24)
    return k.export("tool")


if __name__ == "__main__":
    build()
