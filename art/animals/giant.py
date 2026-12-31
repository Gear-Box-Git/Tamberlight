"""The Sill giant: one of a kind, about 30 m at the back, walking slowly between geysers.

Six pillar legs, a body carrying years of ice, and a trunk that drinks from the vents. A step
takes seven seconds. There is only ever one, and nothing players carry can kill it.
"""
from quad import *

HIDE, FROST, BLACK, ICE = srgb("#56616A"), srgb("#B9C6CC"), srgb("#22282D"), srgb("#A9C4D0")
PH = dict(HL=0.0, ML=1 / 3, FL=2 / 3, HR=0.5, MR=5 / 6, FR=1 / 6)     # wave from back to front


def build():
    c = Creature("sill_giant", 0.21, 42000, 6)
    c.meta["size"] = 52.0
    c.spread = 18
    B = c.bone
    B("body", "root", (0, 21.5, 0)); B("ribs", "body", (0, 20, 1))
    B("chest", "body", (0, 21.5, -7)); B("hips", "body", (0, 21.0, 8))
    c.blob("ribs", (0, 20.3, 1), (6.3, 5.6, 10.0), 2.0)
    c.blob("chest", (0, 21.2, -8), (5.6, 5.9, 7.0), 2.5)
    c.blob("hips", (0, 20.4, 9.5), (5.4, 5.0, 6.4), 2.5)
    c.blob("body", (0, 25.0, 0), (3.6, 3.2, 13.0), 3.0)
    for i in range(12):                                                    # ribs under the hide
        z = -6 + 1.35 * i
        for s in (-1, 1):
            for a in np.linspace(-0.55, 0.75, 9):
                c.blob("ribs", (s * 6.25 * math.cos(a) * (1 - 0.0035 * (z - 1) ** 2), 20.2 + 5.6 * math.sin(a), z + 0.8 * a), (0.42, 0.75, 0.34), 0.7)
    trunk = [v3(0, 22.5, -13.5), v3(0, 21.4, -17.5), v3(0, 18.8, -20.8), v3(0, 15.6, -22.8), v3(0, 12.2, -23.9), v3(0, 9.0, -24.4), v3(0, 6.2, -24.6)]
    t = c.chain("trunk", "chest", trunk)
    c.tube(["chest"] + t, [v3(0, 21.8, -10)] + trunk + [v3(0, 4.0, -24.6)], [4.7, 3.5, 2.75, 2.1, 1.65, 1.32, 1.1, 1.0, 1.25], 1.6, (0.9, 1, 1))
    c.blob(t[0], (0, 23.6, -15.6), (2.7, 1.9, 2.6), 1.5)                    # brow over the trunk root
    for s in (-1, 1):
        for i in range(3):                                                  # three small eyes a side
            c.ball(t[0], (3.02 * s - 0.10 * i * s, 23.1 - 0.62 * i, -15.3 - 0.75 * i), 0.27 - 0.04 * i, srgb("#0B0F12"), 0.05)
        c.blob(t[0], (2.55 * s, 23.9, -15.6), (0.8, 0.45, 1.6), 0.6)
    for i in range(16):                                                     # frost on the crown
        q = v3(c.rng.normal(0, 0.9), 0, c.rng.uniform(-16.8, -11.5)); q[1] = 25.6 - 0.16 * q[0] ** 2 - 0.12 * max(0, -13.5 - q[2]) ** 2 - 0.5
        L = c.rng.uniform(0.7, 2.0)
        c.horn(t[0] if q[2] < -13 else "chest", [q - v3(0, 0.6, 0), q + v3(0, 0.6 * L, 0.2 * L), q + v3(0, L, 0.4 * L)], [0.6, 0.42, 0.06], ICE, 5, 0.14, 0.2, 0.7, 0.0, True)
    for i in range(5):                                                      # lips
        a = 2 * math.pi * i / 5
        d = v3(math.cos(a), 0, math.sin(a))
        pt = v3(0, 4.3, -24.6) + d * 0.75
        q = B(f"lip{i + 1}", t[-1], pt)
        c.tube([q], [pt, pt + d * 0.55 + v3(0, -1.35, 0), pt + d * 0.25 + v3(0, -2.25, 0)][:2], [0.62, 0.34], 0.25)
    tl = c.chain("tail", "hips", [(0, 20.4, 15.2), (0, 18.2, 17.8), (0, 15.4, 19.2), (0, 12.6, 19.8)])
    c.tube(tl, [c.head(b) for b in tl] + [v3(0, 9.6, 20.0)], [2.6, 1.6, 1.05, 0.75, 0.55], 1.2)
    for s, S in ((-1, "L"), (1, "R")):
        for q, z, par, kz in (("F", -8.5, "chest", 1.4), ("M", 0.8, "body", -1.2), ("H", 9.8, "hips", -1.6)):
            pts = [v3(4.3 * s, 19.5, z), v3(6.1 * s, 12.0, z + kz), v3(6.3 * s, 3.4, z)]
            n = q + S
            b = [B(f"{n}_upper", par, pts[0])]
            b.append(B(f"{n}_lower", b[0], pts[1])); b.append(B(f"{n}_foot", b[1], pts[2]))
            c.tube(b[:2], pts, [3.1, 1.95, 1.60], 1.3, (0.9, 1, 1))
            c.blob(b[1], pts[1], (1.95, 2.0, 2.0), 0.9)
            c.tube([b[2]], [pts[2] + v3(0, 0.3, 0), pts[2] * v3(1, 0, 1) + v3(0, 1.35, 0)], [1.65, 2.05], 0.6)
            c.blob(b[2], pts[2] * v3(1, 0, 1) + v3(0, 0.95, -0.2), (2.45, 0.98, 2.6), 0.6)
            for k in range(5):
                a = -math.pi / 2 + (k - 2) * 0.52
                d = v3(math.cos(a), 0, math.sin(a))
                o = pts[2] * v3(1, 0, 1) + d * 2.1
                c.horn(b[2], [o + v3(0, 1.0, 0), o + d * 0.55 + v3(0, 0.75, 0), o + d * 1.0 + v3(0, 0.05, 0)], [0.60, 0.46, 0.08], BLACK, 9, 0.5, 0.6)
            for k in range(7):                                              # icicles behind the knee
                a = c.rng.uniform(0.2, math.pi - 0.2)
                o = pts[1] + v3(1.75 * math.cos(a), -0.6, 1.75 * math.sin(a))
                L = c.rng.uniform(0.8, 2.4)
                c.horn(b[0], [o + v3(0, 0.5, 0), o - v3(0, 0.5 * L, 0), o - v3(0, L, 0)], [0.24, 0.14, 0.02], ICE, 6, 0.12, 0.1)
            c.leg(n, b, pts[2] * v3(1, 0, 1))
    r = c.rng
    for i in range(150):                                                    # a ridge of old ice along the back
        z = r.uniform(-9.5, 14.0)
        h = 28.0 - 0.012 * z * z - 0.6 * (z > 8)
        a = r.normal(0, 0.42)
        p = v3(4.9 * math.sin(a), h - 5.2 * (1 - math.cos(a)) - 0.9, z)
        up = unit(v3(0.75 * math.sin(a) + r.uniform(-0.15, 0.15), 1, 0.35 + r.uniform(-0.2, 0.3)))
        L = r.uniform(1.4, 5.6) * math.exp(-2.6 * a * a) * (0.45 + 0.55 * math.exp(-((z - 1) / 8) ** 2))
        b = "chest" if z < -4 else "body" if z < 5 else "hips"
        w = r.uniform(0.6, 1.5)
        c.horn(b, [p - up * 0.9, p + up * 0.62 * L, p + up * L], [w, w * 0.66, w * 0.10], mix(ICE, FROST, r.random()), int(r.integers(4, 7)), 0.14, 0.2, r.uniform(0.45, 0.9), 0.0, True)
    for i in range(46):                                                     # icicles along the belly
        z = r.uniform(-9, 12); s = 1 if i % 2 else -1
        o = v3(s * r.uniform(3.6, 5.4), 0, z); o[1] = 20.2 - 5.5 * math.sqrt(max(0.05, 1 - (o[0] / 6.3) ** 2 - ((z - 1) / 14) ** 2)) + 0.2
        L = r.uniform(0.7, 3.0)
        c.horn("ribs", [o + v3(0, 0.5, 0), o - v3(0, 0.5 * L, 0), o - v3(0, L, 0)], [0.24, 0.13, 0.02], ICE, 6, 0.12, 0.1)
    clips(c, t, tl)
    return c


def clips(c, trunk, tail):
    def breathe(p, u, n=1):
        p.scale["ribs"] = v3(1 + 0.018 * wave(n * u), 1 + 0.012 * wave(n * u), 1)

    def swing(p, u, a=0.05, n=1):
        for i, b in enumerate(trunk): p.turn(b, x=a * 0.6 * wave(n * u, -0.07 * i), y=0, z=a * wave(n * u, 0.2 - 0.07 * i))
        for i in range(5): p.turn(f"lip{i + 1}", x=0.05 * wave(n * u, 0.1 * i))
        for i, b in enumerate(tail): p.turn(b, z=0.05 * wave(n * u, -0.08 * i), x=0.02 * wave(n * u, -0.1 * i))

    def idle(p, u, t):
        breathe(p, u); p.shift("body", y=-0.45 + 0.08 * wave(u), x=0.25 * wave(u, 0.1)); swing(p, u); return stand(c, p)
    add_clip(c, "idle", 12.0, idle, contacts=planted(c))

    def legs(p, u, T, duty, v, w):
        worst = 0
        for n, L in c.legs.items():
            P, down, q = foot_path(u - PH[n], L["contact"], T, duty, 2.4, v, w)
            pad = 0.0 if down else -0.38 * math.sin(math.pi * q) ** 2 * (1 - 0.7 * q)
            yaw = (-w * (q - 0.5) * duty * T if down else -w * (0.5 - ease(q)) * duty * T)
            worst = max(worst, p.plant(n, P, pad, yaw))
        return worst

    def walk(T, duty, v, w):
        def f(p, u, t):
            breathe(p, u, 2)
            p.shift("body", y=-1.55 + 0.16 * math.cos(6 * math.pi * u), x=0.38 * wave(u, 0.08))
            p.turn("body", z=0.016 * wave(u, 0.1), x=0.008 * wave(3 * u)); p.turn("chest", y=-0.02 * wave(u) + 1.2 * w); p.turn("hips", y=0.02 * wave(u) - 1.2 * w)
            swing(p, u, 0.055); p.turn(trunk[0], y=1.6 * w)
            return legs(p, u, T, duty, v, w)
        return f
    for nm, w in (("walk", 0), ("walk_left", 0.05), ("walk_right", -0.05)):
        add_clip(c, nm, 11.0, walk(11.0, 0.72, 1.1, w), speed=1.1, turn=w, contacts=contacts(c, PH, 0.72), cycle="walk",
                 events=[["step", round(((PH[n]) % 1) * 11, 3), n] for n in PH])
    for nm, w in (("turn_left", 0.045), ("turn_right", -0.045)):
        add_clip(c, nm, 11.0, walk(11.0, 0.72, 0, w), turn=w, contacts=contacts(c, PH, 0.72), cycle="turn")

    REACH = (0.10, 0.12, 0.10, 0.02, -0.05, -0.05, -0.02)

    def drink(p, u, k):
        breathe(p, u, 1); p.shift("body", y=-0.45 - 0.9 * k + 0.08 * wave(u) , z=-0.4 * k); p.turn("body", x=-0.055 * k); p.turn("chest", x=-0.03 * k)
        for b, x in zip(trunk, REACH): p.turn(b, x=-x * k * 0.5)
        for i, b in enumerate(trunk):                                       # swallow runs up from the lips
            s = max(0.0, wave(3 * u, 0.13 * i)) * k
            p.scale[b] = v3(1, 1, 1)
            p.turn(b, z=0.015 * s)
        for i in range(5): p.turn(f"lip{i + 1}", x=0.12 * k * wave(3 * u, 0.1 * i))
        for i, b in enumerate(tail): p.turn(b, z=0.05 * wave(u, -0.08 * i))
        return stand(c, p)
    add_clip(c, "drink", 14.0, lambda p, u, t: drink(p, u, 1), contacts=planted(c))
    add_clip(c, "drink_start", 6.0, lambda p, u, t: drink(p, 0, ease(u)), False, contacts=planted(c), end="drink")
    add_clip(c, "drink_stop", 6.0, lambda p, u, t: drink(p, 0, 1 - ease(u)), False, contacts=planted(c), start="drink", reverse_of="drink_start")

    def call(p, u, t):
        k = keys(t, (0, 0), (3.5, 1), (8.0, 1), (12.0, 0)); breathe(p, 0)
        p.shift("body", y=-0.45 - 0.25 * k); p.turn("chest", x=0.05 * k)
        for b, x in zip(trunk, (0.22, 0.30, 0.36, 0.36, 0.30, 0.24, 0.18)): p.turn(b, x=x * k + 0.012 * k * wave(8 * u))
        for i in range(5):
            a = 2 * math.pi * i / 5
            p.turn(f"lip{i + 1}", x=-0.5 * k * math.sin(a), z=0.5 * k * math.cos(a))
        for i, b in enumerate(tail): p.turn(b, x=0.10 * k)
        return stand(c, p)
    add_clip(c, "call", 12.0, call, False, contacts=planted(c), events=[["raised", 3.4], ["voice", 3.8]])

    def shake(p, u, t):
        k = keys(t, (0, 0), (1.2, 1), (4.0, 1), (5.5, 0)); s = k * wave(t / 0.9)
        p.shift("body", y=-0.45 - 0.3 * k, x=0.30 * s); p.turn("body", z=0.035 * s); p.turn("chest", z=0.03 * s)
        for i, b in enumerate(trunk): p.turn(b, z=0.09 * k * wave(t / 0.9 - 0.10 * i))
        return stand(c, p)
    add_clip(c, "shake", 5.5, shake, False, contacts=planted(c), events=[["ice_falls", 1.5]])


def paint(V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 0.05, 13), noise(V, 0.22, 14)
    col = mix(HIDE, BLACK, np.clip(0.35 + 0.5 * n1 + 0.25 * n2 - (y - 14) / 40, 0, 0.85))
    frost = np.clip(N[:, 1] * 1.3 - 0.15 + 0.55 * n2 + 0.3 * n1, 0, 1) * np.clip((y - 3) / 6, 0.25, 1)
    col = mix(col, FROST, 0.85 * frost)
    salt = np.clip((2.2 - y) / 2.0, 0, 1)
    col = mix(col, FROST * 0.8, 0.45 * salt)
    return dict(col=col, rough=0.86 - 0.35 * frost, bump=1.0)


DETAIL = dict(cells=1.1, folds=0.55, depth=0.14, stretch=(1, 0.7, 1), cell_mix=0.6, fold_mix=1.1, dirt=0.5, blotch=0.12, blotch_mix=0.3)
