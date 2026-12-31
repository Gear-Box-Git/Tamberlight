"""Dune grazer: tall, rust-coloured herd animal of Oru.

It walks on wide split pads that do not sink, filters dust through a throat sac, and sheds
heat through a row of upright plates along the back.
"""
from quad import *

RUST, SAND, DARK, HORN = srgb("#8F5D42"), srgb("#B4936F"), srgb("#4A3226"), srgb("#6B5A4A")


def build():
    c = Creature("dune_grazer", 0.018, 26000)
    c.meta["size"] = 3.4
    B = c.bone
    B("body", "root", (0, 1.55, 0.05)); B("ribs", "body", (0, 1.42, 0))
    B("chest", "body", (0, 1.62, -0.45)); B("hips", "body", (0, 1.62, 0.6))
    neck = c.chain("neck", "chest", [(0, 1.78, -0.85), (0, 1.86, -1.18), (0, 1.80, -1.50)])
    B("head", neck[-1], (0, 1.70, -1.80)); B("jaw", "head", (0, 1.60, -1.86)); B("sac", neck[1], (0, 1.62, -1.42))
    tail = c.chain("tail", "hips", [(0, 1.68, 0.98), (0, 1.52, 1.18), (0, 1.30, 1.28), (0, 1.06, 1.33)])
    # trunk
    c.blob("ribs", (0, 1.44, 0.02), (0.44, 0.47, 0.78), 0.1)
    c.blob("chest", (0, 1.58, -0.50), (0.36, 0.50, 0.46), 0.12)
    c.blob("chest", (0, 1.86, -0.50), (0.17, 0.26, 0.42), 0.14)
    c.blob("hips", (0, 1.60, 0.66), (0.35, 0.36, 0.42), 0.12)
    c.tube(["chest"] + neck[:2] + [neck[2]], [(0, 1.70, -0.62), c.head(neck[0]), c.head(neck[1]), c.head(neck[2]), (0, 1.71, -1.80)],
           [0.33, 0.27, 0.20, 0.165, 0.15], 0.1, (0.85, 1, 1))
    c.blob("sac", (0, 1.53, -1.40), (0.125, 0.17, 0.25), 0.07, rx(0.25))
    # head: long wedge ending in a broad flat lip
    c.tube(["head"], [(0, 1.735, -1.82), (0, 1.60, -2.18)], [0.150, 0.095], 0.06)
    c.blob("head", (0, 1.555, -2.28), (0.135, 0.062, 0.12), 0.05, rx(-0.35))
    c.tube(["head"], [(0, 1.80, -1.86), (0, 1.69, -2.16)], [0.075, 0.05], 0.05)
    c.tube(["jaw"], [(0, 1.60, -1.88), (0, 1.495, -2.20)], [0.085, 0.055], 0.03)
    c.blob("jaw", (0, 1.475, -2.27), (0.11, 0.035, 0.09), 0.03, rx(-0.35))
    for s in (-1, 1):
        c.blob("head", (0.095 * s, 1.765, -1.93), (0.05, 0.045, 0.075), 0.04)      # brow
        c.blob("head", (0.045 * s, 1.675, -2.24), (0.018, 0.03, 0.045), 0.02, rx(-0.6), -1)   # nostril
    c.tube(tail, [c.head(b) for b in tail] + [(0, 0.86, 1.35)], [0.10, 0.06, 0.042, 0.034, 0.03], 0.05)
    # legs
    for s, S in ((-1, "L"), (1, "R")):
        f = [(0.25 * s, 1.52, -0.62), (0.30 * s, 1.05, -0.40), (0.29 * s, 0.56, -0.66), (0.29 * s, 0.13, -0.66)]
        h = [(0.22 * s, 1.55, 0.70), (0.29 * s, 1.05, 0.40), (0.28 * s, 0.63, 0.86), (0.28 * s, 0.13, 0.74)]
        for q, pts, rad in (("F", f, [0.20, 0.125, 0.085, 0.062, 0.066]), ("H", h, [0.25, 0.135, 0.078, 0.062, 0.066])):
            par = "chest" if q == "F" else "hips"
            bs = []
            for nm, pt in zip(("upper", "lower", "cannon", "pad"), pts):
                par = B(f"{q}{S}_{nm}", par, pt); bs.append(par)
            c.tube(bs[:1], pts[:2], rad[:2], 0.13, (0.85, 1, 1))
            c.tube(bs[1:3], pts[1:], rad[1:4], 0.06, (0.85, 1, 1))
            c.blob(bs[1], np.array(pts[1]) + v3(0.01 * s, -0.10, 0.02), (0.088, 0.2, 0.100), 0.08)
            c.blob(bs[2], pts[2], (0.078, 0.095, 0.092), 0.04)
            ank = np.array(pts[3])
            for o in (-1, 1):                                                       # split pad
                a, b = ank + v3(0.025 * o, -0.03, 0.02), ank + v3(0.085 * o, -0.083, -0.19)
                c.tube([bs[3]], [a, b], [0.062, 0.046], 0.025)
                c.horn(bs[3], [b + v3(0, 0.012, 0.02), b + v3(0.012 * o, 0.004, -0.045), b + v3(0.012 * o, -0.024, -0.085)],
                       [0.040, 0.030, 0.006], DARK * 0.6, 8)
            c.blob(bs[3], ank + v3(0, -0.075, 0.03), (0.085, 0.055, 0.11), 0.04)
            c.leg(q + S, bs, ank + v3(0, -0.13, -0.17))
    # back plates: tallest over the shoulder
    for i in range(13):
        t = i / 12
        z = -0.86 + 1.75 * t
        y = 1.965 + 0.125 * math.exp(-((z + 0.52) / 0.36) ** 2) - 0.03 * t - 0.09 * max(0, (-z - 0.72) / 0.14)
        H = 0.06 + 0.20 * math.exp(-((z + 0.40) / 0.5) ** 2)
        b = neck[0] if z < -0.8 else "chest" if z < -0.2 else "body" if z < 0.35 else "hips"
        c.horn(b, [(0, y - 0.16, z - 0.03), (0, y - 0.03, z - 0.01), (0, y + 0.45 * H, z + 0.03), (0, y + 0.85 * H, z + 0.09), (0, y + H, z + 0.15)],
               [0.10, 0.125, 0.115, 0.062, 0.010], mix(HORN, RUST, 0.25 + 0.2 * (i % 2)), 12, 0.65, 0.6, 0.17)
    for s in (-1, 1):
        c.ball("head", (0.123 * s, 1.752, -1.945), 0.034, srgb("#1C120C"), pupil=((s, 0.1, -0.3), 0.93, srgb("#050303")))
        c.horn("head", [(0.09 * s, 1.83, -1.80), (0.17 * s, 1.90, -1.70), (0.21 * s, 1.93, -1.56)], [0.035, 0.022, 0.006], HORN)
    for i in range(16):                                                             # tail tuft
        a = i * 2.4
        o = v3(math.cos(a), 0, math.sin(a)) * 0.022
        c.horn(tail[-1], [v3(0, 0.95, 1.345) + o, v3(0, 0.80, 1.36) + o * 1.9, v3(0, 0.62, 1.38) + o * 1.3], [0.014, 0.012, 0.002], DARK, 5, 0.9)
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


def paint(V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 0.9, 1), noise(V * v3(1, 0.35, 1.6), 1.5, 2)
    col = mix(SAND, RUST, np.clip((y - 1.18) / 0.55 + 0.25 * n1, 0, 1))
    band = np.clip(0.25 + 0.9 * n2, 0, 1) * np.clip((y - 1.3) / 0.3, 0, 1) * np.clip(1.95 - y, 0, .3) / .3
    col = mix(col, DARK, 0.30 * band)                                      # broken flank bars
    leg = np.clip((0.75 - y) / 0.55, 0, 1)
    col = mix(col, DARK, 0.55 * leg)
    muzzle = np.clip((-z - 2.02) / 0.22, 0, 1)
    col = mix(col, DARK * 0.8, 0.8 * muzzle)
    col = mix(col, SAND * 1.05, 0.5 * np.clip((0.05 - np.hypot(np.abs(x) - 0.125, (y - 1.752) * 1.2, ) - np.abs(z + 1.945) * 0.5) / 0.05, 0, 1))
    dust = np.clip(N[:, 1], 0, 1) ** 2 * 0.35 + 0.25 * np.clip((0.35 - y) / 0.35, 0, 1)
    col = mix(col, srgb("#B98A66"), dust)
    return dict(col=col, rough=0.82 - 0.35 * muzzle, bump=0.8 - 0.3 * muzzle)


DETAIL = dict(cells=70, folds=22, depth=0.012, stretch=(1, 0.55, 1), cell_mix=0.45, fold_mix=1.1, dirt=0.35, blotch=5, blotch_mix=0.35)
