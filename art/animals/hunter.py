"""Pack hunter: low, long-bodied runner that works in groups of four to seven.

Four eyes (two for detail, two for movement), a jaw that opens wide, and a collar of quills
that lies flat when it stalks and stands up when it warns. The collar is how packs signal.
"""
from quad import *
from grazer import walk_like, turn_in_place, collapse

ASH, CLAY, INK, BONE = srgb("#7E6E60"), srgb("#A0714F"), srgb("#2B2320"), srgb("#D8CBB4")


GUM, TONGUE = srgb("#4A2A28"), srgb("#8E4F4A")


def build():
    c = Creature("pack_hunter", 0.0062, 30000, 2)
    c.meta["size"] = 1.9
    c.meta["look"] = dict(grain="coat", grain_size=0.16, grain_depth=0.55, grain_shade=0.75, iris="#C98A2B", iris_rim="#3A1C08", white="#5A4A38", combed=True,
                          iris_size=0.84, pupil=[0.20, 0.62], lid="#4A403A")
    c.spread = 12
    B = c.bone
    B("body", "root", (0, 0.78, 0.05)); B("ribs", "body", (0, 0.74, -0.05))
    B("chest", "body", (0, 0.80, -0.25)); B("hips", "body", (0, 0.80, 0.36))
    neck = c.chain("neck", "chest", [(0, 0.86, -0.46), (0, 0.95, -0.62)])
    B("head", neck[-1], (0, 1.02, -0.78)); B("jaw", "head", (0, 0.990, -0.825))
    B("collar_up", neck[0], (0, 0.99, -0.55))
    for s, S in ((-1, "L"), (1, "R")): B(f"collar_{S}", neck[0], (0.09 * s, 0.92, -0.55))
    tail = c.chain("tail", "hips", [(0, 0.82, 0.58), (0, 0.78, 0.80), (0, 0.72, 1.02), (0, 0.67, 1.24), (0, 0.64, 1.45)])
    c.blob("chest", (0, 0.755, -0.24), (0.150, 0.215, 0.29), 0.07)
    c.blob("ribs", (0, 0.755, 0.02), (0.132, 0.160, 0.34), 0.07)
    c.blob("hips", (0, 0.80, 0.40), (0.125, 0.135, 0.24), 0.07)
    c.blob("chest", (0, 0.90, -0.28), (0.07, 0.085, 0.20), 0.07)
    for s in (-1, 1):
        for i in range(6):                                                       # ribs show through
            for q in np.linspace(-0.45, 0.5, 7):
                c.blob("ribs", (0.131 * s * math.cos(q), 0.755 + 0.160 * math.sin(q), -0.08 + 0.055 * i - 0.06 * q), (0.010, 0.022, 0.010), 0.032, rx(-0.35))
        c.blob("chest", (0.105 * s, 0.84, -0.30), (0.040, 0.13, 0.045), 0.05, rx(-0.30))      # shoulder blade
        c.blob("hips", (0.075 * s, 0.885, 0.34), (0.035, 0.030, 0.09), 0.05, rx(0.15))        # hip bone
        c.tube(["chest", neck[0]], [(0.055 * s, 0.77, -0.44), (0.050 * s, 0.875, -0.60), (0.045 * s, 0.975, -0.76)], [0.050, 0.040, 0.030], 0.03)  # neck cords
    c.tube(["chest"] + neck, [(0, 0.83, -0.34), c.head(neck[0]), c.head(neck[1]), (0, 1.01, -0.76)], [0.135, 0.112, 0.092, 0.080], 0.06, (0.85, 1, 1))
    c.blob("head", (0, 1.035, -0.83), (0.078, 0.062, 0.105), 0.04)
    c.tube(["head"], [(0, 1.033, -0.88), (0, 1.000, -1.095)], [0.054, 0.033], 0.035, (1, 0.8, 1))
    c.blob("head", (0, 1.012, -1.100), (0.026, 0.020, 0.024), 0.015)                          # nose pad
    c.blob("head", (0, 1.058, -0.95), (0.014, 0.018, 0.10), 0.02, rx(-0.19))                  # bridge
    c.gape, c.clench = 0.42, 0.05
    J, jr = c.ajar, rx(-c.gape)
    c.tube(["jaw"], [J((0, 0.957, -0.835)), J((0, 0.950, -1.080))], [0.040, 0.021], 0.014, (1, 0.72, 1))
    c.blob("jaw", J((0, 0.946, -1.075)), (0.020, 0.016, 0.022), 0.012, jr)                    # chin
    c.blob("jaw", J((0, 0.981, -0.99)), (0.016, 0.010, 0.10), 0.010, jr @ rx(-0.05), -1)      # bed of the tongue
    lip = lambda t, w0, w1: w0 + (w1 - w0) * t
    for s in (-1, 1):
        c.blob("head", (0.056 * s, 1.022, -0.815), (0.030, 0.042, 0.055), 0.03)               # jaw muscle
        c.tube(["head"], [(0.024 * s, 1.080, -0.945), (0.056 * s, 1.082, -0.895), (0.076 * s, 1.066, -0.830)], [0.009, 0.013, 0.011], 0.016)   # brow
        c.blob("head", (0.056 * s, 1.020, -0.905), (0.016, 0.012, 0.045), 0.02, rx(-0.1))     # cheek bone
        c.tube(["head"], [(0.045 * s, 0.996, -0.870), (0.040 * s, 0.989, -0.97), (0.027 * s, 0.980, -1.092)], [0.011, 0.010, 0.008], 0.008)      # lips
        c.tube(["jaw"], [J((0.037 * s, 0.979, -0.862)), J((0.030 * s, 0.973, -0.97)), J((0.018 * s, 0.963, -1.080))], [0.009, 0.008, 0.006], 0.007)
        c.blob("head", (0.0125 * s, 1.017, -1.122), (0.006, 0.0065, 0.014), 0.006, ry(-0.5 * s), -1)                                             # nostrils
        c.blob("head", (0.084 * s, 1.040, -0.775), (0.012, 0.014, 0.010), 0.008, None, -1)    # ear hole
    c.tube(tail, [c.head(b) for b in tail] + [(0, 0.63, 1.64)], [0.078, 0.052, 0.040, 0.031, 0.022, 0.008], 0.05)
    for s, S in ((-1, "L"), (1, "R")):
        f = [(0.105 * s, 0.74, -0.32), (0.125 * s, 0.50, -0.20), (0.120 * s, 0.24, -0.33), (0.120 * s, 0.055, -0.32)]
        h = [(0.095 * s, 0.78, 0.44), (0.120 * s, 0.52, 0.27), (0.115 * s, 0.31, 0.53), (0.115 * s, 0.055, 0.45)]
        for q, pts, rad in (("F", f, [0.095, 0.045, 0.030, 0.024]), ("H", h, [0.115, 0.050, 0.027, 0.024])):
            par = "chest" if q == "F" else "hips"
            bs = []
            for nm, pt in zip(("upper", "lower", "cannon", "pad"), pts):
                par = B(f"{q}{S}_{nm}", par, pt); bs.append(par)
            c.tube(bs[:1], pts[:2], rad[:2], 0.07, (0.8, 1, 1))
            c.tube(bs[1:3], pts[1:], rad[1:], 0.03, (0.85, 1, 1))
            muscle(c, bs[1], pts[1], pts[2], 0.30, 0.085, (0.034, 0.045), 0.035)
            back = 1 if q == "F" else -1                                                       # elbow behind, kneecap in front
            c.blob(bs[1], np.array(pts[1]) + v3(0, 0.012, 0.026 * back), (0.024, 0.032, 0.026), 0.03)
            c.blob(bs[2], np.array(pts[2]) + v3(0, 0.0, 0.010), (0.027, 0.030, 0.032), 0.02)
            if q == "H":
                c.tube(bs[1:2], [np.array(pts[2]) + v3(0, 0.016, 0.022), np.array(pts[1]) * 0.45 + np.array(pts[2]) * 0.55 + v3(0, 0.0, 0.035)], [0.010, 0.016], 0.02)   # heel cord
            ank = np.array(pts[3])
            for o in (-1, 1):                                                                  # cords down the shank
                c.tube(bs[2:3], [np.array(pts[2]) + v3(0.012 * o, -0.02, -0.018), ank + v3(0.014 * o, 0.02, -0.020)], [0.009, 0.008], 0.010)
            c.blob(bs[3], ank + v3(0, -0.018, -0.02), (0.034, 0.028, 0.05), 0.02)
            c.blob(bs[3], ank + v3(0, -0.040, -0.030), (0.026, 0.014, 0.026), 0.008)          # sole
            for o in (-1, 0, 1):
                a, b = ank + v3(0.018 * o, -0.018, -0.03), ank + v3(0.036 * o, -0.034, -0.088 - 0.012 * (o == 0))
                c.tube([bs[3]], [a, a * 0.4 + b * 0.6 + v3(0, 0.007, 0), b], [0.018, 0.0165, 0.0155], 0.008)
                c.blob(bs[3], b + v3(0, -0.010, 0.006), (0.0125, 0.0095, 0.018), 0.005)       # toe pads
                c.nail(bs[3], [b + v3(0, 0.004, -0.004), b + v3(0.003 * o, 0.008, -0.030), b + v3(0.004 * o, 0.001, -0.050), b + v3(0.005 * o, -0.016, -0.062)],
                       [(0.0105), 0.0090, 0.0062, 0.0010], lambda V, t: mix(INK * 1.5, INK * 0.7, t), 0.30, 12, rough=0.28, detail=0.15)
            c.leg(q + S, bs, ank + v3(0, -0.055, -0.095))
    # teeth: seated in the gums, the upper ones hang outside the lower jaw
    ivory = lambda V, t: mix(mix(BONE, srgb("#8A6A44"), 0.6), BONE, t * 2.5)
    for s in (-1, 1):
        for i in range(10):
            t = i / 9
            z = -0.890 - 0.200 * t
            long_ = {7: 0.030, 8: 0.024, 3: 0.021}.get(i, 0.0135)
            xw, y = 0.0415 - 0.0160 * t, 0.990 - 0.013 * t
            r = 0.0048 if long_ > 0.02 else 0.0040
            c.horn("head", [(xw * s, y + 0.006, z), (xw * 1.05 * s, y - 0.55 * long_, z - 0.001), (xw * 0.98 * s, y - long_, z + 0.004)], [r, r * 0.8, 0.0006], ivory, 8, 0.22, 0, detail=0)
            xw, y, long_ = 0.0320 - 0.0150 * t, 0.978 - 0.012 * t, 0.011 + 0.010 * (i == 8)
            z += 0.011
            c.horn("jaw", [J((xw * s, y - 0.006, z)), J((xw * 1.04 * s, y + 0.5 * long_, z)), J((xw * 0.98 * s, y + long_, z + 0.003))], [0.0040, 0.0031, 0.0006], ivory, 8, 0.22, 0, detail=0)
        c.eye("head", (0.0555 * s, 1.0555, -0.905), 0.0175, (s, 0.12, -0.80), 1, opening=(0.97, 0.66), lid=0.42)
        c.eye("head", (0.0745 * s, 1.0490, -0.846), 0.0105, (s, 0.10, -0.10), 2, opening=(0.95, 0.75), lid=0.40, seg=18)
        for i in range(3):                                                                    # stiff hairs behind the ear hole
            p = v3(0.072 * s, 1.062 - 0.016 * i, -0.772)
            c.horn("head", [p, p + v3(0.016 * s, 0.006, 0.030), p + v3(0.020 * s, 0.004, 0.066)], [0.0042, 0.0034, 0.0006], INK, 6, 0.6, 0)
    tongue = [J((0, 0.970, -0.850)), J((0, 0.975, -0.93)), J((0, 0.971, -1.02)), J((0, 0.963, -1.068))]
    c.loft("jaw", tongue, [(0.007, 0.018), (0.0085, 0.021), (0.007, 0.016), (0.004, 0.009)], TONGUE, 14, 4, rough=0.25, bump=0.3, detail=0.5)
    # quills: three groups so the collar can fan
    r = c.rng
    for i in range(150):
        a = r.uniform(-1.95, 1.95)
        z = -0.580 + 0.045 * r.random()
        cy = 0.945 - 0.45 * (z + 0.62)
        d = v3(math.sin(a), math.cos(a), 0)
        base = v3(0, cy, z) + d * v3(0.070, 0.085, 0)
        g = "collar_up" if abs(a) < 0.75 else "collar_L" if a < 0 else "collar_R"
        L = r.uniform(0.11, 0.24) * (1 - 0.18 * abs(a))
        bk = v3(0, 0.03, 1)
        w = r.uniform(0.7, 1.1)
        pale = i % 3 == 0
        c.horn(g, [base - d * 0.030 - v3(0, 0, 0.012), base + (0.42 * d + bk) * L * 0.5, base + (0.44 * d + bk) * L], [0.0050 * w, 0.0042 * w, 0.0005],
               (lambda V, t: mix(INK, BONE, np.clip(np.sin(t * 9 + 0.5) * 2, 0, 0.85))) if pale else mix(INK, ASH, r.uniform(0, .4)), 5, 0.4, 0, detail=0, stick=(base, -0.012))
    for i in range(110):                                                                 # crest along the spine
        t = (i + r.random()) / 110
        z = -0.42 + 1.02 * t
        q = r.uniform(0.6, 1.2) * (1 - 0.35 * t)
        x = r.normal(0, 0.010)
        p = v3(x, 0.955 - 0.035 * t - 0.03 * math.sin(math.pi * t), z)
        c.horn("chest" if z < -0.08 else "body" if z < 0.22 else "hips", [p, p + v3(x * 0.6, 0.034 * q, 0.034 * q), p + v3(x * 1.6, 0.050 * q, 0.092 * q)],
               [0.0042, 0.0036, 0.0005], mix(INK, ASH, r.uniform(0, 0.35)), 5, 0.5, 0, detail=0, stick=(p, -0.006))
    clips(c, neck, tail)
    return c


def clips(c, neck, tail):
    def breathe(p, u, n=2, k=1.0):
        s = wave(n * u)
        p.scale["ribs"] = v3(1 + 0.03 * k * s, 1 + 0.02 * k * s, 1)

    def collar(p, a):
        """0 lies flat, 1 stands."""
        p.turn("collar_up", x=0.95 * a); p.turn("collar_L", y=-0.85 * a); p.turn("collar_R", y=0.85 * a)

    def idle(p, u, t):
        breathe(p, u); p.shift("body", y=-0.035 + 0.003 * wave(2 * u), x=0.005 * wave(u))
        for b in neck: p.turn(b, y=0.08 * wave(u), x=0.02 * wave(2 * u))
        p.turn("head", y=0.14 * wave(u, -0.08)); collar(p, 0.10)
        tail_sway(p, tail, u, 0.10, 1)
        return stand(c, p)
    add_clip(c, "idle", 4.0, idle, contacts=planted(c))

    def walk(v, T, duty, w=0.0, low=0.0):
        def f(p, u, t):
            breathe(p, u, 1)
            p.shift("body", y=-0.045 - 0.055 * low + 0.008 * math.cos(4 * math.pi * u + 0.6), x=0.010 * wave(u, 0.1))
            p.turn("chest", y=-0.07 * wave(u, 0.05) + 0.15 * w, z=0.03 * wave(u)); p.turn("hips", y=0.07 * wave(u, 0.05) - 0.15 * w)
            for i, b in enumerate(neck):
                p.turn(b, x=-0.22 * low + 0.03 * math.cos(4 * math.pi * u - 0.6 * i), y=0.05 * wave(u, 0.05) + 0.2 * w)
            p.turn("head", x=0.38 * low - 0.03 * math.cos(4 * math.pi * u - 1.4)); collar(p, 0.06 * (1 - low))
            tail_sway(p, tail, u, 0.13 - 0.05 * low, 1, droop=0.03)
            return gait(c, p, u, T, duty, WALK, 0.075, v, w, heel=0.65, fold=0.8, width=0.75)
        return f
    walk_like(c, "walk", 1.1, 0.78, 0.60, walk, 0.6)
    walk_like(c, "stalk", 0.55, 1.25, 0.70, lambda v, T, d, w: walk(v, T, d, w, 1.0), 0.4)

    def trot(v, T, duty, w=0.0):
        def f(p, u, t):
            breathe(p, u, 2)
            p.shift("body", y=-0.055 + 0.022 * math.cos(4 * math.pi * (u - 0.44)))
            p.turn("body", z=-0.06 * w); p.turn("chest", y=-0.04 * wave(u) + 0.1 * w); p.turn("hips", y=0.05 * wave(u) - 0.1 * w)
            for b in neck: p.turn(b, x=-0.05, y=0.12 * w)
            p.turn("head", x=0.08 - 0.03 * math.cos(4 * math.pi * (u - 0.40)))
            for i, b in enumerate(tail): p.turn(b, x=0.05 + 0.05 * math.cos(4 * math.pi * u - 0.7 * i), y=0.05 * wave(u, -0.1 * i))
            return gait(c, p, u, T, duty, TROT, 0.13, v, w, heel=0.8, fold=1.0, width=0.65)
        return f
    walk_like(c, "trot", 3.4, 0.50, 0.38, trot, 0.7, TROT)

    def run(v, T, duty, w=0.0, snap=0.0):
        def f(p, u, t):
            j = snap * keys(u, (0.05, 0), (0.45, 1), (0.60, 0)); r = snap * keys(u, (0.1, 0), (0.55, 1), (0.95, 0))
            p.turn("jaw", x=-0.8 * j); p.turn(neck[1], x=0.15 * r); p.turn("head", x=0.15 * r, y=0.25 * r)
            breathe(p, u, 1, 1.5)
            a = math.cos(2 * math.pi * (u - 0.92))
            p.shift("body", y=-0.095 + 0.024 * math.cos(2 * math.pi * (u - 0.86)))
            p.turn("body", x=0.07 * wave(u, 0.42), z=-0.08 * w)
            p.turn("chest", x=0.22 * a); p.turn("hips", x=0.30 * a)
            for i, b in enumerate(neck): p.turn(b, x=-0.14 - 0.08 * a, y=0.08 * w)
            p.turn("head", x=0.24 - 0.06 * a)
            for i, b in enumerate(tail): p.turn(b, x=(-0.36 * a - 0.08 if i == 0 else 0.0) + 0.10 * wave(u, 0.3 - 0.1 * i))
            return gait(c, p, u, T, duty, GALLOP, 0.12, v, w, heel=0.9, fold=1.15, width=0.7, lead=dict(F=-0.03, H=0.02), hind=(0.25, 2.3))
        return f
    walk_like(c, "run", 11.0, 0.38, 0.14, run, 0.6, GALLOP)
    add_clip(c, "run_bite", 0.38, run(11.0, 0.38, 0.14, 0.0, 1.0), speed=11.0, contacts=contacts(c, GALLOP, 0.14), cycle="run_bite", events=[["hit", 0.22]])
    turn_in_place(c, 1.6, 0.9, 0.62, 0.06, neck, tail)

    def threat(p, u, t):
        a = keys(t, (0, 0), (0.4, 1), (1.9, 1), (2.4, 0))
        j = keys(t, (0.3, 0), (0.55, 1), (1.6, 0.8), (2.0, 0))
        breathe(p, u, 4, a)
        p.shift("body", y=-0.035 - 0.06 * a, z=0.05 * a); p.turn("body", x=-0.06 * a)
        p.turn(neck[0], x=-0.12 * a, y=0.12 * a * wave(3 * u)); p.turn("head", x=0.16 * a, z=0.10 * a * wave(3 * u, 0.1))
        p.turn("jaw", x=-0.55 * j); collar(p, 0.10 + 0.90 * a)
        for i, b in enumerate(tail): p.turn(b, x=0.22 * a, y=0.16 * a * wave(4 * u, -0.1 * i))
        return stand(c, p)
    add_clip(c, "threat", 2.4, threat, False, contacts=planted(c), events=[["collar_up", 0.4], ["voice", 0.55]])

    def call(p, u, t):
        a = keys(t, (0, 0), (0.5, 1), (2.1, 1), (2.7, 0)); j = keys(t, (0.4, 0), (0.7, 1), (1.9, 0.7), (2.2, 0))
        p.shift("body", y=-0.035); p.turn("chest", x=0.10 * a)
        for b in neck: p.turn(b, x=0.32 * a)
        p.turn("head", x=0.25 * a); p.turn("jaw", x=-0.34 * j); collar(p, 0.10 + 0.25 * j)
        return stand(c, p)
    add_clip(c, "call", 2.7, call, False, contacts=planted(c), events=[["voice", 0.7]])

    def bite(p, u, t):
        w = keys(t, (0, 0), (0.18, 1), (0.30, 0)); s = keys(t, (0.18, 0), (0.32, 1), (0.42, 1), (0.8, 0))
        j = keys(t, (0.05, 0), (0.24, 1), (0.33, 0))
        p.shift("body", y=-0.035 - 0.04 * w, z=0.06 * w - 0.13 * s); p.turn("body", x=-0.04 * s)
        for b in neck: p.turn(b, x=0.20 * w - 0.16 * s)
        p.turn("head", x=-0.12 * w + 0.20 * s); p.turn("jaw", x=-0.75 * j); collar(p, 0.10 + 0.5 * (w + s))
        for b in tail: p.turn(b, x=0.1 * s)
        return stand(c, p)
    add_clip(c, "bite", 0.8, bite, False, contacts=planted(c), events=[["jaw_open", 0.24], ["hit", 0.33]])

    def feed(p, u, t):
        breathe(p, u, 2); s = wave(4 * u) * (1 if u < 0.5 else 0.3)
        p.shift("body", y=-0.10, z=-0.02); p.turn("body", x=-0.14)
        p.turn(neck[0], x=-0.66); p.turn(neck[1], x=-0.42 + 0.05 * s, y=0.10 * s); p.turn("head", x=-0.05 + 0.10 * s, y=0.14 * s)
        p.turn("jaw", x=-0.18 - 0.16 * wave(6 * u)); tail_sway(p, tail, u, 0.08, 1)
        return stand(c, p)
    add_clip(c, "feed", 2.6, feed, contacts=planted(c))

    def hurt(p, u, t):
        a = keys(t, (0, 0), (0.10, 1), (0.45, 0))
        p.shift("body", y=-0.035 - 0.04 * a, x=0.03 * a); p.turn("body", z=0.10 * a); p.turn(neck[0], y=0.4 * a); p.turn("jaw", x=-0.4 * a); collar(p, 0.1 + 0.6 * a)
        return stand(c, p)
    add_clip(c, "hurt", 0.45, hurt, False, contacts=planted(c))
    collapse(c, 1.5, 0.62, neck, tail)


def paint(c, V, N, W):
    x, y, z = V.T
    n1, n2, n3 = noise(V, 2.0, 5), noise(V * v3(1, 0.5, 1), 4.0, 6), noise(V, 13.0, 7)
    col = mix(CLAY * 1.10, ASH, np.clip((y - 0.66) / 0.16 + 0.35 * n1 + 0.2 * n3, 0, 1))
    col = mix(col, INK, 0.75 * np.clip((y - 0.86 + 0.05 * n2 + 0.02 * n3) / 0.09, 0, 1) * np.clip((z + 0.75) / 0.1, 0, 1))
    stripe = np.clip(2.6 * np.sin(z * 34 + 3.0 * n1 + 0.8 * n3 + 2 * np.abs(x) * 12) - 1.0, 0, 1) * np.clip((y - 0.62) / 0.1, 0, 1) * (z > -0.35)
    col = mix(col, INK, 0.75 * stripe)
    spots = np.clip(2.5 * noise(V, 9.0, 21) - 0.7, 0, 1) * np.clip((0.62 - y) / 0.1, 0, 1)
    col = mix(col, INK, 0.45 * spots)
    col = mix(col, INK, 0.7 * np.clip((0.40 - y + 0.05 * n3) / 0.30, 0, 1))
    face = np.clip((-z - 0.80) / 0.08, 0, 1)
    col = mix(col, INK * 1.3, 0.70 * face * np.clip((y - 0.990) / 0.03, 0, 1))
    # the lower face and the mouth, worked out with the jaw shut
    jw = W[:, c.order.index("jaw")]
    S = np.where(jw[:, None] > 0.5, c.shut(V), V)
    M = np.where(jw[:, None] > 0.5, N @ rx(-c.gape), N)
    line = 0.988 - 0.055 * (-S[:, 2] - 0.86)
    low = face * np.clip((line + 0.012 - S[:, 1]) / 0.02, 0, 1)
    col = mix(col, BONE * 0.62, 0.55 * low * (0.8 + 0.2 * n3))
    inside = (S[:, 2] < -0.835) * np.where(jw > 0.5, np.clip((M[:, 1] - 0.45) * 4, 0, 1) * (S[:, 1] > line - 0.035), np.clip((-M[:, 1] - 0.45) * 4, 0, 1) * (S[:, 1] < line + 0.035)) * (np.abs(x) < 0.05)
    col = mix(col, GUM, inside)
    rim = face * np.exp(-((S[:, 1] - line) / 0.006) ** 2) * (1 - inside)
    col = mix(col, INK * 0.8, 0.8 * rim)
    pad = np.clip((-z - 1.108) / 0.008, 0, 1) * (jw < 0.5)
    col = mix(col, INK * 0.6, pad)
    hole = np.exp(-(((np.abs(x) - 0.0125) / 0.006) ** 2 + ((y - 1.017) / 0.0065) ** 2)) * (z < -1.09) + np.exp(-((np.abs(x) - 0.078) ** 2 + (y - 1.040) ** 2 + (z + 0.775) ** 2) / 0.010 ** 2)
    col = mix(col, INK * 0.15, np.clip(hole * 1.4, 0, 1))
    sole = np.clip(-N[:, 1] * 2 - 0.8, 0, 1) * (y < 0.03)
    col = mix(col, INK * 0.7, sole)
    tip = np.clip((z - 1.15) / 0.3, 0, 1)
    col = mix(col, INK, 0.7 * tip)
    wet = np.clip(inside + pad, 0, 1)
    return dict(col=col, rough=0.74 - 0.45 * wet, bump=0.6, detail=np.clip(1.0 - 0.75 * wet - 0.6 * sole - 0.3 * low, 0, 1))


DETAIL = dict(cells=90, folds=26, depth=0.0035, stretch=(1, 1, 0.45), cell_mix=0.15, fold_mix=0.9, dirt=0.22, blotch=14, blotch_mix=0.35)
