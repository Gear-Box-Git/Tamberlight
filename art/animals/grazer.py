"""Dune grazer: tall, rust-coloured herd animal of Oru.

It walks on wide split pads that do not sink, filters dust through a throat sac, and sheds
heat through a row of upright plates along the back.
"""
from quad import *

RUST, SAND, DARK, HORN = srgb("#8F5D42"), srgb("#B4936F"), srgb("#4A3226"), srgb("#6B5A4A")


GUM, TONGUE = srgb("#5C3A36"), srgb("#7E4A52")


def plate(c, bone, at, H, W, lean, col):
    """An upright heat plate: a thin leaf with a thick root, a worn edge and ribs fanning from the root."""
    n, m = 12, 11
    at = np.asarray(at, float)
    G, C, Th, Dt = [], [], [], []
    for i, u in enumerate(np.linspace(0, 1, n)):
        w = W * (0.62 + 0.9 * u - 0.35 * u * u) * math.sqrt(max(0.0, 1 - max(0, (u - 0.45) / 0.55) ** 2.4)) + 0.002
        row, cr, tr, dr = [], [], [], []
        for v in np.linspace(-1, 1, m):
            nick = 0.012 * math.sin(9 * u + 5 * v + at[2] * 40) * u * abs(v)
            y = -0.10 + (H + 0.10) * u - 0.10 * H * v * v * u
            row.append(at + v3(0.006 * math.sin(v * 9) * u, y, w * (v + nick) + lean * u * u * H))
            tr.append(0.030 * (1 - u) ** 0.7 * (1 - 0.75 * v * v) + 0.0045 + 0.004 * max(0, math.sin((v + 1) * 11)) * (1 - u))
            rib = 0.5 + 0.5 * math.sin((v + 1) * 11)
            cr.append(mix(mix(col, DARK, 0.25 * rib), srgb("#A8573A"), 0.55 * u ** 2)); dr.append(0.7)
        G.append(row); C.append(cr); Th.append(tr); Dt.append([0.15 + 0.75 * u] * m)
    c.sheet(G, [[{bone: 1.0}] * m] * n, C, np.array(Th), 0.62, 0.5, thin=np.array(Dt), detail=0.5)


def build():
    c = Creature("dune_grazer", 0.0125, 30000)
    c.meta["size"] = 3.4
    c.meta["look"] = dict(grain="hide", grain_size=0.20, grain_depth=0.45, grain_shade=0.45, iris="#5A3416", iris_rim="#160B05", white="#4A3428",
                          iris_size=0.92, pupil=[0.62, 0.24], lid="#6E4A35", through="#6A2A18")
    B = c.bone
    B("body", "root", (0, 1.55, 0.05)); B("ribs", "body", (0, 1.42, 0))
    B("chest", "body", (0, 1.62, -0.45)); B("hips", "body", (0, 1.62, 0.6))
    neck = c.chain("neck", "chest", [(0, 1.78, -0.85), (0, 1.86, -1.18), (0, 1.80, -1.50)])
    B("head", neck[-1], (0, 1.70, -1.80)); B("jaw", "head", (0, 1.60, -1.90)); B("sac", neck[1], (0, 1.62, -1.42))
    tail = c.chain("tail", "hips", [(0, 1.68, 0.98), (0, 1.52, 1.18), (0, 1.30, 1.28), (0, 1.06, 1.33)])
    # trunk
    c.blob("ribs", (0, 1.44, 0.02), (0.44, 0.47, 0.78), 0.1)
    c.blob("chest", (0, 1.58, -0.50), (0.36, 0.50, 0.46), 0.12)
    c.blob("chest", (0, 1.86, -0.50), (0.17, 0.26, 0.42), 0.14)
    c.blob("hips", (0, 1.60, 0.66), (0.35, 0.36, 0.42), 0.12)
    for s in (-1, 1):
        c.blob("chest", (0.27 * s, 1.72, -0.50), (0.09, 0.32, 0.12), 0.12, rx(-0.25))          # shoulder blade
        c.blob("hips", (0.20 * s, 1.88, 0.52), (0.09, 0.08, 0.22), 0.12, rx(0.15))             # hip bone
        for i in range(6):
            for q in np.linspace(-0.45, 0.5, 7):
                c.blob("ribs", (0.435 * s * math.cos(q), 1.44 + 0.465 * math.sin(q), -0.28 + 0.13 * i - 0.10 * q), (0.03, 0.055, 0.026), 0.09, rx(-0.3))
        c.tube(["chest", neck[0], neck[1]], [(0.13 * s, 1.60, -0.80), (0.11 * s, 1.72, -1.10), (0.085 * s, 1.72, -1.45), (0.07 * s, 1.68, -1.78)], [0.10, 0.075, 0.055, 0.05], 0.06)
    c.tube(["chest"] + neck[:2] + [neck[2]], [(0, 1.70, -0.62), c.head(neck[0]), c.head(neck[1]), c.head(neck[2]), (0, 1.71, -1.80)],
           [0.33, 0.27, 0.20, 0.165, 0.15], 0.1, (0.85, 1, 1))
    c.blob("sac", (0, 1.53, -1.40), (0.125, 0.17, 0.25), 0.07, rx(0.25))
    # head: long wedge ending in a broad flat lip
    c.tube(["head"], [(0, 1.735, -1.82), (0, 1.608, -2.18)], [0.150, 0.095], 0.06)
    c.blob("head", (0, 1.560, -2.28), (0.135, 0.060, 0.12), 0.05, rx(-0.35))
    c.tube(["head"], [(0, 1.80, -1.86), (0, 1.69, -2.16)], [0.075, 0.05], 0.05)
    c.gape, c.clench = 0.34, 0.07
    J, jr = c.ajar, rx(-c.gape)
    c.tube(["jaw"], [J((0, 1.562, -1.92)), J((0, 1.478, -2.20))], [0.072, 0.050], 0.030, (1.15, 0.75, 1))
    c.blob("jaw", J((0, 1.474, -2.255)), (0.108, 0.034, 0.095), 0.025, jr @ rx(-0.35))
    c.blob("jaw", J((0, 1.520, -2.10)), (0.045, 0.016, 0.16), 0.02, jr @ rx(-0.33), -1)       # bed of the tongue
    c.blob("head", (0, 1.500, -2.24), (0.085, 0.018, 0.14), 0.02, rx(-0.35), -1)              # roof of the mouth
    for s in (-1, 1):
        c.tube(["head"], [(0.085 * s, 1.822, -1.86), (0.128 * s, 1.806, -1.935), (0.100 * s, 1.775, -2.02)], [0.024, 0.028, 0.020], 0.035)      # brow
        c.blob("head", (0.090 * s, 1.690, -1.98), (0.035, 0.024, 0.10), 0.04, rx(-0.3))       # cheek bone
        c.blob("head", (0.100 * s, 1.640, -1.86), (0.055, 0.080, 0.075), 0.05)                # jaw muscle
        c.tube(["head"], [(0.085 * s, 1.560, -2.02), (0.108 * s, 1.530, -2.18), (0.115 * s, 1.512, -2.30)], [0.022, 0.024, 0.024], 0.025)       # hanging upper lip
        c.blob("head", (0.056 * s, 1.632, -2.285), (0.030, 0.026, 0.042), 0.025)              # rim of the nostril
        c.blob("head", (0.062 * s, 1.632, -2.322), (0.015, 0.017, 0.036), 0.010, ry(-0.5 * s), -1)
    c.tube(tail, [c.head(b) for b in tail] + [(0, 0.86, 1.35)], [0.10, 0.06, 0.042, 0.034, 0.026], 0.05)
    # legs
    for s, S in ((-1, "L"), (1, "R")):
        f = [(0.25 * s, 1.52, -0.62), (0.30 * s, 1.05, -0.40), (0.29 * s, 0.56, -0.66), (0.29 * s, 0.13, -0.66)]
        h = [(0.22 * s, 1.55, 0.70), (0.29 * s, 1.05, 0.40), (0.28 * s, 0.63, 0.86), (0.28 * s, 0.13, 0.74)]
        for q, pts, rad in (("F", f, [0.20, 0.110, 0.074, 0.058, 0.066]), ("H", h, [0.25, 0.120, 0.068, 0.058, 0.066])):
            par = "chest" if q == "F" else "hips"
            bs = []
            for nm, pt in zip(("upper", "lower", "cannon", "pad"), pts):
                par = B(f"{q}{S}_{nm}", par, pt); bs.append(par)
            c.tube(bs[:1], pts[:2], rad[:2], 0.13, (0.85, 1, 1))
            c.tube(bs[1:3], pts[1:], rad[1:4], 0.06, (0.85, 1, 1))
            muscle(c, bs[1], pts[1], pts[2], 0.30, 0.19, (0.082, 0.105), 0.08)
            back = 1 if q == "F" else -1
            c.blob(bs[1], np.array(pts[1]) + v3(0, 0.02, 0.065 * back), (0.052, 0.07, 0.055), 0.07)          # elbow or kneecap
            c.blob(bs[2], np.array(pts[2]) + v3(0, 0.005, -0.012 * back), (0.072, 0.085, 0.082), 0.045)
            c.blob(bs[2], np.array(pts[2]) + v3(0, 0.0, -0.060 * back), (0.040, 0.050, 0.032), 0.035)
            c.tube(bs[2:3], [np.array(pts[2]) + v3(0, -0.06, 0.045), np.array(pts[3]) + v3(0, 0.03, 0.055)], [0.030, 0.026], 0.030)           # tendon
            ank = np.array(pts[3])
            for o in (-1, 1):                                                       # split pad
                a, b = ank + v3(0.025 * o, -0.03, 0.02), ank + v3(0.085 * o, -0.083, -0.19)
                c.tube([bs[3]], [a, b], [0.062, 0.046], 0.025)
                for k in range(3):                                                  # creases over the toe
                    g = 0.45 + 0.2 * k
                    c.blob(bs[3], a * (1 - g) + b * g + v3(0, 0.050 - 0.006 * k, 0), (0.046, 0.012, 0.014), 0.018)
                c.nail(bs[3], [b + v3(0, 0.004, 0.005), b + v3(0.006 * o, 0.006, -0.040), b + v3(0.011 * o, -0.010, -0.082), b + v3(0.013 * o, -0.036, -0.108)],
                       [(0.036), 0.034, 0.022, 0.004], lambda V, t: mix(DARK * 1.1, DARK * 0.45, t + 0.25 * noise(V, 12, 3)), 0.24, 16, rough=0.42, bump=0.4, detail=0.35)
            c.blob(bs[3], ank + v3(0, -0.075, 0.03), (0.085, 0.055, 0.11), 0.04)
            c.horn(bs[3], [ank + v3(0, -0.035, 0.095), ank + v3(0, -0.045, 0.135), ank + v3(0, -0.075, 0.150)], [0.022, 0.017, 0.004], DARK * 0.7, 12, 0.45, 0.3, detail=0.3)   # dew claw
            c.leg(q + S, bs, ank + v3(0, -0.13, -0.17))
    # back plates: tallest over the shoulder, standing alternately a little left and right
    for i in range(13):
        t = i / 12
        z = -0.86 + 1.75 * t
        y = 1.965 + 0.125 * math.exp(-((z + 0.52) / 0.36) ** 2) - 0.03 * t - 0.09 * max(0, (-z - 0.72) / 0.14)
        H = 0.09 + 0.21 * math.exp(-((z + 0.40) / 0.5) ** 2)
        b = neck[0] if z < -0.8 else "chest" if z < -0.2 else "body" if z < 0.35 else "hips"
        plate(c, b, (0.022 * (-1) ** i, y - 0.02, z), H, 0.060 + 0.25 * H, 0.35, mix(HORN, RUST, 0.25 + 0.2 * (i % 2)))
    for s in (-1, 1):
        c.eye("head", (0.108 * s, 1.752, -1.950), 0.040, (s, 0.08, -0.42), 1, opening=(0.97, 0.70), lid=0.45)
        c.loft("head", [(0.08 * s, 1.815, -1.80), (0.115 * s, 1.865, -1.765), (0.17 * s, 1.905, -1.69), (0.205 * s, 1.93, -1.60), (0.215 * s, 1.955, -1.50)],
               [0.036, 0.031, 0.023, 0.014, 0.003], lambda V, t: mix(HORN, DARK, np.clip(t * 1.2 - 0.2 + 0.15 * np.sin(t * 90), 0, 1)), 16, 6, ridges=(6, 0.10), rough=0.5, bump=0.5, detail=0.35)
        # ear: a cupped leaf
        g = []
        for u in np.linspace(0, 1, 9):
            w = 0.034 * math.sin(math.pi * min(1, 0.22 + 0.78 * u)) ** 0.7 + 0.002
            mid = v3(0.118 * s, 1.765, -1.775) + v3(0.085 * s, 0.010, 0.085) * u + v3(0, -0.035 * u * u, 0)
            g.append([mid + v3(0.012 * s * (1 - v * v) * -1, w * v, 0.010 * v * v) for v in np.linspace(-1, 1, 7)])
        c.sheet(g, [[{"head": 1.0}] * 7] * 9, [[mix(mix(RUST, DARK, 0.25), srgb("#A86B58"), 0.6 * (1 - abs(v))) for v in np.linspace(-1, 1, 7)]] * 9, 0.007, 0.75, 0.3, thin=0.8, detail=0.6)
        for i in range(24):                                                         # comb of stiff hairs that strains the dust
            t = i / 23
            p = v3((0.030 + 0.062 * math.sin(t * 1.5)) * s, 1.505 + 0.030 * t, -2.335 + 0.21 * t ** 1.4)
            c.horn("head", [p + v3(0, 0.015, 0), p - v3(0, 0.012, 0), p - v3(0.004 * s, 0.024, -0.004)], [0.0040, 0.0034, 0.0014], mix(SAND, HORN, 0.4), 6, 0.6, 0.1, detail=0)
        for i in range(4):                                                          # cropping teeth in the lower jaw
            q = J((0.011 * s + 0.021 * i * s, 1.488 - 0.002 * i, -2.308 + 0.0055 * i * i))
            up = jr @ v3(0, 1, -0.25)
            c.loft("jaw", [q - up * 0.016, q + up * 0.004, q + up * 0.012], [(0.0065, 0.0095), (0.0062, 0.0098), (0.0025, 0.0085)], mix(SAND, srgb("#D9CDB2"), 0.7), 10, 3, (0, 0, 1), rough=0.3, bump=0.1, detail=0.1)
    c.loft("jaw", [J((0, 1.540, -1.95)), J((0, 1.520, -2.07)), J((0, 1.490, -2.18)), J((0, 1.470, -2.27))], [(0.016, 0.036), (0.020, 0.044), (0.017, 0.042), (0.008, 0.024)], TONGUE, 18, 5, rough=0.3, bump=0.4, detail=0.5)
    r = c.rng
    for i in range(70):                                                             # tail tuft
        a = i * 2.4
        t = r.uniform(0, 1) ** 0.7
        o = v3(math.cos(a), 0, math.sin(a))
        p = v3(0, 1.00 - 0.15 * t, 1.337 + 0.02 * t) + o * 0.020
        L = r.uniform(0.18, 0.34)
        c.horn(tail[-1], [p, p + v3(0, -0.45 * L, 0.02) + o * 0.022, p + v3(0, -L, 0.04) + o * r.uniform(0.0, 0.03)], [0.0052, 0.0050, 0.0007], mix(DARK, RUST, r.uniform(0, 0.35)), 5, 0.75, 0, detail=0)
    clips(c, neck, tail)
    return c


def clips(c, neck, tail):
    def calm(p, u, k=1.0, carry=1.0):
        """Breathing, and the head carried high unless told otherwise."""
        for b, x in zip(neck + ["head"], (0.40, 0.16, -0.10, -0.30)):
            p.turn(b, x=x * carry)
        p.scale["ribs"] = v3(1 + 0.018 * k * wave(2 * u), 1 + 0.012 * k * wave(2 * u), 1)
        p.scale["sac"] = v3(1 + 0.10 * k * wave(2 * u, 0.4), 1 + 0.07 * k * wave(2 * u, 0.4), 1)

    def neck_down(p, a, yaw=0.0):
        """a=1 puts the lips on the sand."""
        for b, x in zip(neck, (-0.72, -0.50, -0.18)):
            p.turn(b, x=x * a, y=yaw)
        p.turn("head", x=0.32 * a, y=yaw)

    def idle(p, u, t):
        calm(p, u); p.shift("body", y=-0.045 + 0.006 * wave(2 * u), x=0.012 * wave(u))
        for i, b in enumerate(neck):
            p.turn(b, x=0.02 * wave(2 * u, -0.05 * i), y=0.06 * wave(u, -0.05 * i))
        p.turn("head", y=0.05 * wave(u, -0.2))
        tail_sway(p, tail, u, 0.10, 2)
        return stand(c, p)
    add_clip(c, "idle", 5.0, idle, contacts=planted(c))

    def dip(p, u, a, chew=0.0):
        calm(p, u, 1, 1 - a)
        p.shift("body", y=-0.045 - 0.07 * a, z=-0.03 * a); p.turn("body", x=-0.10 * a)
        neck_down(p, a, 0.10 * a * wave(u))
        p.turn("jaw", x=-0.16 * chew)
        tail_sway(p, tail, u, 0.10, 2)
        return stand(c, p)
    add_clip(c, "graze", 6.0, lambda p, u, t: dip(p, u, 1 + 0.03 * wave(3 * u), a_chew(u)), contacts=planted(c))
    add_clip(c, "graze_start", 1.6, lambda p, u, t: dip(p, 0, ease(u)), False, contacts=planted(c), end="graze")
    add_clip(c, "graze_stop", 1.4, lambda p, u, t: dip(p, 0, 1 - ease(u)), False, contacts=planted(c), start="graze", reverse_of="graze_start")

    def walk(v, T, duty, w=0.0):
        def f(p, u, t):
            calm(p, u)
            p.shift("body", y=-0.085 + 0.020 * math.cos(4 * math.pi * u + 0.6), x=0.022 * wave(u, 0.1))
            p.turn("body", y=0.02 * wave(u), z=0.025 * wave(u, 0.1))
            p.turn("chest", y=-0.05 * wave(u, 0.05) + 0.12 * w); p.turn("hips", y=0.05 * wave(u, 0.05) - 0.12 * w, z=0.03 * wave(u))
            for i, b in enumerate(neck):
                p.turn(b, x=0.035 * math.cos(4 * math.pi * u - 0.6 * i), y=0.2 * w)
            p.turn("head", x=-0.05 * math.cos(4 * math.pi * u - 1.6))
            tail_sway(p, tail, u, 0.13, 1, droop=0.02)
            return gait(c, p, u, T, duty, WALK, 0.17, v, w)
        return f
    walk_like(c, "walk", 1.3, 1.30, 0.64, walk, 0.35)

    def run(v, T, duty, w=0.0):
        def f(p, u, t):
            calm(p, u, 2, 0.45)
            a = math.cos(2 * math.pi * (u - 0.90))              # gathered in the air at 0.9
            p.shift("body", y=-0.13 + 0.055 * math.cos(2 * math.pi * (u - 0.86)))
            p.turn("body", x=0.055 * wave(u, 0.42), z=-0.10 * w)
            p.turn("chest", x=0.10 * a); p.turn("hips", x=0.20 * a)
            for i, b in enumerate(neck):
                p.turn(b, x=-0.06 - 0.05 * wave(u, 0.38 - 0.05 * i), y=0.10 * w)
            p.turn("head", x=0.12 + 0.06 * wave(u, 0.2))
            for i, b in enumerate(tail):
                p.turn(b, x=0.30 - 0.05 * i + 0.12 * wave(u, 0.3 - 0.09 * i))
            return gait(c, p, u, T, duty, GALLOP, 0.30, v, w, heel=0.8, fold=1.0, lead=dict(F=-0.05, H=-0.10))
        return f
    c.gallop = True
    walk_like(c, "run", 8.5, 0.56, 0.20, run, 0.45, GALLOP)

    turn_in_place(c, 0.55, 1.7, 0.66, 0.12, neck, tail)

    def alert(p, u, t):
        a = keys(t, (0, 0), (0.35, 1), (1.9, 1), (2.5, 0))
        calm(p, 0); p.shift("body", y=-0.045 + 0.02 * a)
        p.turn(neck[0], x=0.42 * a); p.turn(neck[1], x=0.16 * a); p.turn("head", x=-0.42 * a)
        s = keys(t, (0.4, 0), (0.8, 0.35), (1.1, 0.35), (1.6, -0.35), (1.9, -0.35), (2.4, 0))
        p.turn(neck[2], y=0.5 * s); p.turn("head", y=s)
        for b in tail: p.turn(b, x=0.28 * a)
        return stand(c, p)
    add_clip(c, "alert", 2.5, alert, False, contacts=planted(c), events=[["look", 0.35]])

    def call(p, u, t):
        a = keys(t, (0, 0), (0.6, 1), (1.7, 1), (2.4, 0))
        o = keys(t, (0.45, 0), (0.7, 1), (1.6, 0.8), (1.9, 0))
        calm(p, 0); p.shift("body", y=-0.045); p.turn(neck[0], x=0.20 * a); p.turn("head", x=0.25 * a); p.turn("jaw", x=-0.42 * o)
        s = keys(t, (0, 0), (0.6, 1), (1.7, 0.1), (2.4, 0))
        p.scale["sac"] = v3(1 + 0.75 * s, 1 + 0.5 * s, 1 + 0.35 * s)
        return stand(c, p)
    add_clip(c, "call", 2.4, call, False, contacts=planted(c), events=[["sac_full", 0.6], ["voice", 0.7]])

    # lie down front first, as heavy grazers do; get up hind first
    def lie(p, k, u):
        front, back = ease(k / 0.55), ease((k - 0.4) / 0.6)
        calm(p, u)
        p.shift("body", y=-0.045 - 0.42 * front - 0.42 * back, z=0.05 * front)
        p.turn("body", x=-0.30 * front + 0.30 * back)
        p.turn(neck[0], x=0.22 * front - 0.05 * back); p.turn("head", x=0.1 * front - 0.1 * back)
        for b in tail: p.turn(b, x=-0.24 * back)
        tgt = dict(FL=v3(0, 0, -0.16 * front), FR=v3(0, 0, -0.16 * front), HL=v3(-0.10, 0, -0.42) * back, HR=v3(0.10, 0, -0.42) * back)
        can = dict(FL=-1.45 * front, FR=-1.45 * front, HL=1.25 * back, HR=1.25 * back)
        for n in tgt:
            if n[0] == "F": tgt[n] = v3(0, 0.10 * front, 0.42 * front)
        pads = dict(FL=-2.7 * front, FR=-2.7 * front, HL=0, HR=0)
        return stand(c, p, 0, tgt, pads, can)
    add_clip(c, "lie_down", 3.2, lambda p, u, t: lie(p, u, 0), False, end="rest", events=[["front_down", 1.7], ["hind_down", 3.0]])
    add_clip(c, "rest", 6.0, lambda p, u, t: lie(p, 1, u))
    add_clip(c, "get_up", 2.8, lambda p, u, t: lie(p, 1 - u, 0), False, start="rest", reverse_of="lie_down", events=[["hind_up", 1.6], ["front_up", 2.6]])

    def hurt(p, u, t):
        a = keys(t, (0, 0), (0.12, 1), (0.55, 0))
        calm(p, 0); p.shift("body", y=-0.045 - 0.05 * a, x=0.05 * a); p.turn("body", z=0.06 * a)
        p.turn(neck[0], y=0.25 * a, x=0.2 * a); p.turn("jaw", x=-0.3 * a)
        return stand(c, p)
    add_clip(c, "hurt", 0.55, hurt, False, contacts=planted(c))
    collapse(c, 2.2, 1.12, neck, tail, list(zip(neck + ["head"], (0.40, 0.16, -0.10, -0.30))))


def a_chew(u):
    return max(0.0, wave(9 * u)) * (1.0 if (u * 3) % 1 < 0.8 else 0.0)


def walk_like(c, name, v, T, duty, make, w, phases=WALK):
    """Straight, left and right versions share one rhythm, so they can be blended."""
    for suffix, ww in (("", 0.0), ("_left", w), ("_right", -w)):
        add_clip(c, name + suffix, T, make(v, T, duty, ww), speed=v, turn=ww, contacts=contacts(c, phases, duty),
                 cycle=name)


def turn_in_place(c, w, T, duty, lift, neck, tail):
    for nm, ww in (("turn_left", w), ("turn_right", -w)):
        def f(p, u, t, ww=ww):
            p.shift("body", y=-0.07 * c.meta["size"] / 3.4 + 0.008 * math.cos(4 * math.pi * u))
            p.turn("chest", y=0.12 * ww); p.turn("hips", y=-0.12 * ww)
            for b in neck: p.turn(b, y=0.28 * ww)
            tail_sway(p, tail, u, 0.06, 1)
            return gait(c, p, u, T, duty, WALK, lift, 0, ww, heel=0.35, fold=0.45)
        add_clip(c, nm, T, f, turn=ww, contacts=contacts(c, WALK, duty), cycle="turn")


def collapse(c, seconds, fall, neck, tail, carry=()):
    """Knees give, then the body rolls on to its right side and stays there."""
    def f(p, u, t):
        k, r = keys(t, (0, 0), (seconds * 0.45, 1)), keys(t, (seconds * 0.3, 0), (seconds * 0.8, 1))
        p.shift("body", y=-fall * (0.38 * k + 0.62 * r), x=0.95 * fall * r)
        p.turn("body", z=-1.45 * r, x=-0.12 * k * (1 - r))
        for b, x in carry: p.turn(b, x=x * (1 - k))
        for i, b in enumerate(neck): p.turn(b, x=-0.16 * k + 0.10 * r, z=-0.05 * r, y=-0.04 * r)
        for b in tail: p.turn(b, x=-0.05 * r)
        p.turn("jaw", x=-0.2 * r)
        s = fall / 1.12
        for n, L in c.legs.items():                     # feet stay put while the body goes over them
            right, front = n[1] == "R", n[0] == "F"
            end = v3(-0.12 if right else 0.02, 0.16 if right else 0.46, L["contact"][2] / s + (0.22 if front else -0.25) + (0.1 if right else -0.1)) * s
            P = L["contact"] * (1 - r) + end * r
            P[1] += 0.10 * s * math.sin(math.pi * r)
            fold = 0.5 * k * (-1 if front else 1)
            p.plant(n, P, -0.5 * r, 0.0, fold, rz(-1.35 * r))
    add_clip(c, "collapse", seconds, f, False, end="dead", fade=seconds * 0.4, events=[["knees", seconds * 0.4], ["ground", seconds * 0.8]])


def paint(c, V, N, W):
    x, y, z = V.T
    n1, n2, n3 = noise(V, 0.9, 1), noise(V * v3(1, 0.35, 1.6), 1.5, 2), noise(V, 7.0, 3)
    col = mix(SAND, RUST, np.clip((y - 1.18) / 0.55 + 0.25 * n1 + 0.12 * n3, 0, 1))
    band = np.clip(1.6 * n2 + 0.25 * n3 - 0.1, 0, 1) * np.clip((y - 1.15) / 0.3, 0, 1) * np.clip(2.05 - y, 0, .3) / .3
    col = mix(col, DARK, 0.42 * band * (z > -1.7))                         # broken flank bars
    speck = np.clip(2.6 * noise(V, 5.5, 17) - 1.0, 0, 1)
    col = mix(col, SAND * 1.1, 0.35 * speck * np.clip((y - 1.3) / 0.3, 0, 1))
    leg = np.clip((0.75 - y + 0.06 * n3) / 0.55, 0, 1)
    col = mix(col, DARK, 0.55 * leg)
    muzzle = np.clip((-z - 2.02) / 0.22, 0, 1)
    col = mix(col, DARK * 0.9, 0.75 * muzzle * (0.85 + 0.15 * n3))
    col = mix(col, SAND * 1.05, 0.45 * np.clip(1.5 - np.sqrt((y - 1.752) ** 2 + (z + 1.945) ** 2) / 0.06, 0, 1) * (np.abs(x) > 0.05))
    sac = W[:, c.order.index("sac")]
    vein = np.clip(1.4 - np.abs(noise(V * v3(1, 0.6, 1), 3.0, 31)) * 14, 0, 1)
    col = mix(col, srgb("#B06A52"), sac * (0.30 + 0.45 * vein))
    dust = np.clip(N[:, 1], 0, 1) ** 2 * 0.35 + 0.25 * np.clip((0.35 - y) / 0.35, 0, 1)
    col = mix(col, srgb("#B98A66"), dust * (1 - 0.8 * muzzle))
    jw = W[:, c.order.index("jaw")] > 0.5
    S = np.where(jw[:, None], c.shut(V), V)
    M = np.where(jw[:, None], N @ rx(-c.gape), N)
    line = 1.505 + 0.36 * (S[:, 2] + 2.28)
    inside = (S[:, 2] < -1.93) * np.where(jw, np.clip((M[:, 1] - 0.45) * 4, 0, 1) * (S[:, 1] > line - 0.05), np.clip((-M[:, 1] - 0.35) * 4, 0, 1) * (S[:, 1] < line + 0.03) * (np.abs(x) < 0.10))
    col = mix(col, GUM, inside)
    rim = np.exp(-((S[:, 1] - line) / 0.012) ** 2) * muzzle * (1 - inside)
    col = mix(col, DARK * 0.45, 0.7 * rim)
    hole = np.exp(-(((np.abs(x) - 0.064) / 0.014) ** 2 + ((y - 1.632) / 0.016) ** 2)) * (z < -2.25) * ~jw
    col = mix(col, DARK * 0.12, np.clip(hole * 1.5, 0, 1))
    sole = np.clip(-N[:, 1] * 2 - 0.8, 0, 1) * (y < 0.07)
    col = mix(col, DARK * 0.8, 0.8 * sole)
    wet = np.clip(inside + 0.8 * hole, 0, 1)
    return dict(col=col, rough=0.84 - 0.28 * muzzle - 0.3 * wet, bump=0.6, detail=np.clip(1 - 0.35 * muzzle - 0.7 * wet - 0.3 * sac, 0, 1), thin=0.6 * sac)


DETAIL = dict(cells=34, folds=9, depth=0.006, stretch=(1, 0.55, 1), cell_mix=0.25, fold_mix=0.9, dirt=0.20, blotch=5, blotch_mix=0.35)
