"""Pack hunter: low, long-bodied runner that works in groups of four to seven.

Four eyes (two for detail, two for movement), a jaw that opens wide, and a collar of quills
that lies flat when it stalks and stands up when it warns. The collar is how packs signal.
"""
from quad import *
from grazer import walk_like, turn_in_place, collapse

ASH, CLAY, INK, BONE = srgb("#7E6E60"), srgb("#A0714F"), srgb("#2B2320"), srgb("#D8CBB4")


def build():
    c = Creature("pack_hunter", 0.0075, 24000, 2)
    c.meta["size"] = 1.9
    B = c.bone
    B("body", "root", (0, 0.78, 0.05)); B("ribs", "body", (0, 0.74, -0.05))
    B("chest", "body", (0, 0.80, -0.25)); B("hips", "body", (0, 0.80, 0.36))
    neck = c.chain("neck", "chest", [(0, 0.86, -0.46), (0, 0.95, -0.62)])
    B("head", neck[-1], (0, 1.02, -0.78)); B("jaw", "head", (0, 0.985, -0.84))
    B("collar_up", neck[0], (0, 0.99, -0.55))
    for s, S in ((-1, "L"), (1, "R")): B(f"collar_{S}", neck[0], (0.09 * s, 0.92, -0.55))
    tail = c.chain("tail", "hips", [(0, 0.82, 0.58), (0, 0.78, 0.80), (0, 0.72, 1.02), (0, 0.67, 1.24), (0, 0.64, 1.45)])
    c.blob("chest", (0, 0.755, -0.24), (0.150, 0.215, 0.29), 0.07)
    c.blob("ribs", (0, 0.755, 0.02), (0.132, 0.160, 0.34), 0.07)
    c.blob("hips", (0, 0.80, 0.40), (0.125, 0.135, 0.24), 0.07)
    c.blob("chest", (0, 0.90, -0.28), (0.07, 0.085, 0.20), 0.07)
    c.tube(["chest"] + neck, [(0, 0.83, -0.34), c.head(neck[0]), c.head(neck[1]), (0, 1.01, -0.76)], [0.135, 0.112, 0.092, 0.080], 0.06, (0.85, 1, 1))
    c.blob("head", (0, 1.035, -0.83), (0.080, 0.066, 0.105), 0.04)
    c.tube(["head"], [(0, 1.035, -0.88), (0, 0.995, -1.10)], [0.056, 0.030], 0.035, (1, 0.8, 1))
    c.tube(["jaw"], [(0, 0.982, -0.84), (0, 0.948, -1.07)], [0.046, 0.022], 0.012, (1, 0.75, 1))
    c.blob("jaw", (0, 0.979, -1.05), (0.09, 0.0085, 0.165), 0.006, rx(0.10), -1)            # mouth
    for s in (-1, 1):
        c.blob("head", (0.058 * s, 1.030, -0.82), (0.034, 0.045, 0.06), 0.03)            # jaw muscle
        c.blob("head", (0.047 * s, 1.072, -0.885), (0.022, 0.017, 0.045), 0.02)          # brow
        c.blob("head", (0.013 * s, 1.018, -1.122), (0.007, 0.008, 0.012), 0.008, None, -1)
    c.tube(tail, [c.head(b) for b in tail] + [(0, 0.63, 1.64)], [0.078, 0.052, 0.040, 0.031, 0.022, 0.008], 0.05)
    for s, S in ((-1, "L"), (1, "R")):
        f = [(0.105 * s, 0.74, -0.32), (0.125 * s, 0.50, -0.20), (0.120 * s, 0.24, -0.33), (0.120 * s, 0.055, -0.32)]
        h = [(0.095 * s, 0.78, 0.44), (0.120 * s, 0.52, 0.27), (0.115 * s, 0.31, 0.53), (0.115 * s, 0.055, 0.45)]
        for q, pts, rad in (("F", f, [0.095, 0.052, 0.032, 0.026]), ("H", h, [0.115, 0.060, 0.030, 0.026])):
            par = "chest" if q == "F" else "hips"
            bs = []
            for nm, pt in zip(("upper", "lower", "cannon", "pad"), pts):
                par = B(f"{q}{S}_{nm}", par, pt); bs.append(par)
            c.tube(bs[:1], pts[:2], rad[:2], 0.07, (0.8, 1, 1))
            c.tube(bs[1:3], pts[1:], rad[1:], 0.03, (0.85, 1, 1))
            c.blob(bs[1], np.array(pts[1]) + v3(0, -0.055, 0.012), (0.036, 0.095, 0.042), 0.04)
            ank = np.array(pts[3])
            c.blob(bs[3], ank + v3(0, -0.018, -0.02), (0.036, 0.030, 0.05), 0.02)
            for o in (-1, 0, 1):
                a, b = ank + v3(0.018 * o, -0.018, -0.03), ank + v3(0.036 * o, -0.036, -0.088 - 0.012 * (o == 0))
                c.tube([bs[3]], [a, b], [0.021, 0.017], 0.010)
                c.horn(bs[3], [b + v3(0, 0.008, 0), b + v3(0.003 * o, 0.006, -0.030), b + v3(0.004 * o, -0.014, -0.052)], [0.0105, 0.008, 0.0015], INK, 7, 0.35)
            c.leg(q + S, bs, ank + v3(0, -0.055, -0.095))
    # teeth
    for s in (-1, 1):
        for i in range(8):
            t = i / 7
            z = -0.905 - 0.185 * t
            xw = 0.043 - 0.021 * t
            L = 0.030 if i in (5, 6) else 0.016
            c.horn("head", [(xw * s, 0.997 - 0.006 * t, z), (xw * s, 0.997 - 0.006 * t - 0.6 * L, z - 0.001), (xw * s * 0.95, 0.997 - 0.006 * t - L, z + 0.003)], [0.0052, 0.004, 0.0008], BONE, 6, 0.25, 0)
            c.horn("jaw", [(xw * s * 0.86, 0.960 - 0.010 * t, z + 0.012), (xw * s * 0.86, 0.967 - 0.010 * t + 0.45 * L, z + 0.012), (xw * s * 0.84, 0.967 - 0.010 * t + 0.8 * L, z + 0.015)], [0.0048, 0.0036, 0.0008], BONE, 6, 0.25, 0)
        c.ball("head", (0.057 * s, 1.052, -0.905), 0.0165, srgb("#B07A2A"), 0.05, pupil=((s, 0.15, -0.9), 0.80, srgb("#060403")))
        c.ball("head", (0.079 * s, 1.050, -0.845), 0.0110, srgb("#140E0A"), 0.05)
    # quills: three groups so the collar can fan
    r = c.rng
    for i in range(130):
        a = r.uniform(-1.95, 1.95)
        z = -0.63 + 0.20 * r.random()
        cy = 0.945 - 0.45 * (z + 0.62)
        d = v3(math.sin(a), math.cos(a), 0)
        base = v3(0, cy, z) + d * v3(0.070, 0.085, 0)
        g = "collar_up" if abs(a) < 0.75 else "collar_L" if a < 0 else "collar_R"
        L = r.uniform(0.13, 0.24) * (1 - 0.18 * abs(a))
        bk = v3(0, 0.03, 1)
        c.horn(g, [base, base + (0.38 * d + bk) * L * 0.5, base + (0.44 * d + bk) * L], [0.0052, 0.0044, 0.0006],
               mix(INK, BONE, 0.75 if i % 4 == 0 else r.uniform(0, .25)), 5, 0.4, 0)
    for i in range(46):                                                                 # spine crest
        t = i / 45
        z = -0.42 + 1.0 * t + r.uniform(-0.012, 0.012)
        q = r.uniform(0.5, 1.25)
        p = v3(r.uniform(-0.012, 0.012), 0.955 - 0.035 * t - 0.03 * math.sin(math.pi * t), z)
        c.horn("chest" if z < -0.08 else "body" if z < 0.22 else "hips", [p - v3(0, 0.03, 0), p + v3(0, 0.03 * q, 0.05), p + v3(r.uniform(-0.02, 0.02), 0.040 * q, 0.12 * q)], [0.006, 0.005, 0.0008], INK, 5, 0.5, 0)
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


def paint(V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 2.0, 5), noise(V * v3(1, 0.5, 1), 4.0, 6)
    col = mix(CLAY * 1.15, ASH, np.clip((y - 0.66) / 0.16 + 0.35 * n1, 0, 1))
    col = mix(col, INK, 0.75 * np.clip((y - 0.86 + 0.05 * n2) / 0.09, 0, 1) * np.clip((z + 0.75) / 0.1, 0, 1))
    stripe = np.clip(2.2 * np.sin(z * 34 + 3.0 * n1 + 2 * np.abs(x) * 12) - 1.0, 0, 1) * np.clip((y - 0.66) / 0.1, 0, 1) * (z > -0.35)
    col = mix(col, INK, 0.6 * stripe)
    col = mix(col, INK, 0.7 * np.clip((0.40 - y) / 0.30, 0, 1))
    face = np.clip((-z - 0.80) / 0.08, 0, 1)
    col = mix(col, INK * 1.2, 0.85 * face * np.clip((y - 0.985) / 0.03, 0, 1))
    col = mix(col, BONE * 0.7, 0.55 * face * np.clip((1.0 - y) / 0.03, 0, 1))
    tip = np.clip((z - 1.15) / 0.3, 0, 1)
    col = mix(col, INK, 0.7 * tip)
    return dict(col=col, rough=0.72 - 0.2 * face, bump=0.85)


DETAIL = dict(cells=130, folds=60, depth=0.005, stretch=(1, 1, 0.30), cell_mix=0.25, fold_mix=1.2, dirt=0.4, blotch=9, blotch_mix=0.3)
