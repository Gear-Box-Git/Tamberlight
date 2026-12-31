"""Cloth body that armour is shown on for review until it hangs on the game's own character.
Not used by the game: client/gear/dev/shot.gd puts it under a set. One per maker, in that maker's suit cloth."""
import math
import sys

from worn import JOINTS, TORSO_SKIN, Ball, Worn, limb, noise

CLOTH = {"harrow": ("canvas_tan", 0.006, True), "ostrell": ("canvas_olive", 0.003, False), "reefwright": ("leather_dark", 0.0008, False),
         "calloway": ("canvas_ivory", 0.0012, False), "dray": ("canvas_grey", 0.003, False)}


def body(maker):
    mat, fold, quilt = CLOTH[maker]
    k = Worn("stand_in_" + maker)

    def folds(seed, scale=1.0, fine=1.0):
        def f(t, a):
            h = noise(t * scale, a, seed, fine) * fold
            if quilt:
                h += 0.006 * abs(math.sin(math.pi * t * scale * 11)) ** 0.5 - 0.004
            return h
        return f

    with k.on("chest"):
        k._skin(TORSO_SKIN, 0.81, 1.505, mat, 90, 60, folds(1.0))
        k.lathe([(1.490, 0.0), (1.490, 0.098), (1.500, 0.104), (1.512, 0.104), (1.518, 0.096), (1.518, 0.0)], "steel", (0, -0.004, 0), (90, 0, 0), 40)
    for s in (1, -1):
        for name, t0, t1, scale in (("upper_arm", -0.22, 1.08, 0.28), ("forearm", -0.10, 0.99, 0.25), ("thigh", -0.12, 1.06, 0.43), ("shin", -0.08, 1.02, 0.41)):
            with k.on(name, s):
                k._skin(limb(name, s), t0, t1, mat, 44, 30, folds(s + scale * 9, scale))
        with k.on("forearm", s):
            k.band(limb("forearm", s), (0.95, 1.0), "steel", 0.001, 0.006)
        hand(k, s)
        with k.on("foot", s):
            k._skin(limb("shin", s), 0.9, 1.12, "rubber", 6, 20)  # boots come with the armour
    with k.on("head"):
        k._skin(Ball((0, 0.012, 1.655), (0.078, 0.098, 0.115)), 0.02, 0.98, "skin_cloth", 20, 24)
    k.export("armour")


def hand(k, s):
    w = limb("forearm", s)
    x, y, z = JOINTS["hand"]
    with k.on("hand", s):
        palm = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.024, 0.043, 0.056), 2.6, s)
        k._skin(palm, 0.03, 0.97, "leather_dark", 14, 18)
        for i in range(4):
            fy = y + 0.040 - i * 0.021
            long = (0.066, 0.074, 0.070, 0.056)[i]
            k.sweep([(x * s + 0.010 * s, fy, z - 0.092), (x * s + 0.008 * s, fy + 0.004, z - 0.092 - long * 0.5), (x * s - 0.008 * s, fy + 0.006, z - 0.092 - long)],
                    0.0105, "leather_dark", 10, radii=[1.0, 0.95, 0.75])
        k.sweep([(x * s - 0.006 * s, y + 0.038, z - 0.036), (x * s - 0.018 * s, y + 0.062, z - 0.064), (x * s - 0.022 * s, y + 0.066, z - 0.096)], 0.0118, "leather_dark", 10,
                radii=[1.1, 1.0, 0.8])
    return w


if __name__ == "__main__":
    for maker in sys.argv[1:] or CLOTH:
        body(maker)
