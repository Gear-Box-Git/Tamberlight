"""Cave crab: blind, pale and flat, with eight walking legs, two unequal claws and long feelers.

It faces -Z like everything else but prefers to walk sideways, so it has real sideways clips.
"""
from quad import *

PALE, AMBER, MOSS, NAIL = srgb("#B9AB97"), srgb("#8E5F38"), srgb("#4E4A3C"), srgb("#2A211B")
SIDE = ((-1, "L"), (1, "R"))


def build():
    c = Creature("cave_crab", 0.0065, 26000, 3)
    c.meta["size"] = 1.0
    B = c.bone
    B("body", "root", (0, 0.27, 0))
    c.blob("body", (0, 0.285, 0.02), (0.30, 0.085, 0.215), 0.03)
    c.blob("body", (0, 0.250, 0.0), (0.225, 0.075, 0.165), 0.03)
    c.blob("body", (0, 0.27, -0.165), (0.135, 0.050, 0.060), 0.03)
    for s in (-1, 1):
        c.blob("body", (0.135 * s, 0.340, 0.05), (0.11, 0.035, 0.12), 0.03)
        c.blob("body", (0.0, 0.352, 0.05 + 0.06 * s), (0.07, 0.024, 0.06), 0.02)
    r = c.rng
    for i in range(34):                                                       # knobs on the rim and shell
        a = 2 * math.pi * i / 34
        p = v3(0.292 * math.cos(a), 0.292, 0.02 + 0.208 * math.sin(a))
        o = v3(math.cos(a), 0.25, math.sin(a))
        if p[2] > -0.16:
            c.horn("body", [p - o * 0.02, p + o * 0.012, p + o * 0.034], [0.018, 0.012, 0.002], mix(AMBER, NAIL, 0.4), 7, 0.5, 0.4)
    for i in range(40):
        x, z = r.uniform(-0.2, 0.2), r.uniform(-0.11, 0.17)
        y = 0.285 + 0.085 * math.sqrt(max(0.05, 1 - (x / 0.30) ** 2 - ((z - 0.02) / 0.215) ** 2)) + 0.004
        c.blob("body", (x, y, z), (0.016, 0.014, 0.016), 0.012)
    for s, S in SIDE:
        for i, ang in enumerate((-0.62, -0.20, 0.22, 0.64)):
            d = v3(math.cos(ang) * s, 0, math.sin(ang))
            hip = v3(0, 0.255, 0.02) + d * v3(0.215, 0, 0.165)
            R = 0.95 + 0.10 * (i in (1, 2))
            pts = [hip, hip + d * 0.150 * R + v3(0, 0.125, 0), hip + d * 0.285 * R + v3(0, 0.010, 0), hip + d * 0.335 * R + v3(0, -0.255, 0)]
            n = f"{S}{i + 1}"
            bs = [B(f"{n}_thigh", "body", pts[0])]
            bs.append(B(f"{n}_shin", bs[0], pts[1])); bs.append(B(f"{n}_point", bs[1], pts[2]))
            c.tube(bs, [pts[0], pts[1], pts[2]], [0.034, 0.028, 0.021], 0.012, (1, 1, 1))
            c.blob(bs[1], pts[1], (0.030, 0.030, 0.030), 0.01)
            c.horn(bs[2], [pts[2] + v3(0, 0.012, 0), pts[2] * 0.6 + pts[3] * 0.4 + d * 0.012, pts[3]], [0.020, 0.0145, 0.003], mix(AMBER, NAIL, 0.35), 8, 0.4, 0.4)
            c.leg(n, bs, pts[3])
        big = 1.0 if s > 0 else 0.72                                          # right claw is the crusher
        a = [v3(0.135 * s, 0.262, -0.150), v3(0.245 * s, 0.295, -0.255), v3(0.165 * s, 0.250, -0.360)]
        arm = [B(f"arm_{S}", "body", a[0])]
        arm.append(B(f"wrist_{S}", arm[0], a[1])); arm.append(B(f"claw_{S}", arm[1], a[2]))
        fg = B(f"finger_{S}", arm[2], a[2] + v3(0.012 * s, 0.018 * big, -0.075 * big))
        c.tube(arm[:2], a, [0.034, 0.036, 0.030], 0.014)
        c.blob(arm[2], a[2] + v3(-0.005 * s, 0, -0.050 * big), (0.040 * big, 0.056 * big, 0.080 * big), 0.015)
        q = a[2] + v3(-0.015 * s, -0.022 * big, -0.10 * big)
        c.horn(arm[2], [q, q + v3(-0.012 * s, 0.002, -0.055 * big), q + v3(-0.03 * s, 0.022, -0.105 * big)], [0.030 * big, 0.020 * big, 0.003], mix(AMBER, NAIL, 0.6), 9, 0.35, 0.3)
        q = c.head(fg)
        c.horn(fg, [q, q + v3(-0.010 * s, 0.022 * big, -0.045 * big), q + v3(-0.034 * s, -0.004 * big, -0.092 * big)], [0.024 * big, 0.018 * big, 0.003], mix(AMBER, NAIL, 0.6), 9, 0.35, 0.3)
        f0 = [v3(0.050 * s, 0.290, -0.205), v3(0.105 * s, 0.375, -0.300), v3(0.170 * s, 0.400, -0.420), v3(0.235 * s, 0.370, -0.545)]
        fl = c.chain(f"feeler_{S}", "body", f0[:3])
        for i in range(3):
            c.horn(fl[i], [f0[i], f0[i + 1]], [0.0085 - 0.0024 * i, 0.0061 - 0.0024 * i], AMBER, 6, 0.5, 0)
        for i in range(3):                                                    # mouth parts
            m = v3((0.018 + 0.020 * i) * s, 0.245, -0.212 + 0.008 * i)
            c.horn("body", [m, m + v3(0, -0.028, -0.018), m + v3(-0.006 * s, -0.052, -0.008)], [0.010, 0.008, 0.002], mix(PALE, AMBER, 0.5), 6)
        c.ball("body", (0.055 * s, 0.296, -0.213), 0.008, PALE * 0.9, 0.4)    # sightless eye buds
    clips(c)
    return c


# two sets of four, each side alternating
PH = {f"{S}{i + 1}": ((i * 0.26) + (0.5 if S == "R" else 0.0)) % 1 for _, S in SIDE for i in range(4)}


def walk_legs(c, p, u, T, duty, lift, v=0.0, w=0.0, side=0.0, ph=PH):
    worst = 0
    for n, L in c.legs.items():
        P, _, q = foot_path(u - ph[n], L["contact"], T, duty, lift, v, w, side)
        worst = max(worst, tip_plant(c, p, n, P))
    return worst


def tip_plant(c, p, n, P):
    """The last joint leans so its point stays put while the knee stays high."""
    L = c.legs[n]
    hip = c.head(L["bones"][0])
    d = P - L["contact"]
    out = unit((L["contact"] - hip) * v3(1, 0, 1))
    side = np.cross(out, v3(0, 1, 0))
    lean = np.clip((d @ out) * 2.2, -0.6, 0.6)
    sway = np.clip((d @ side) * 1.6, -0.5, 0.5)
    F = np.stack([out, v3(0, 1, 0), side], 1)
    p.world[L["bones"][2]] = F @ rz(lean) @ rx(-sway) @ F.T
    R = p.world[L["bones"][2]]
    joint = P - R @ (L["contact"] - c.head(L["bones"][2]))
    # two-bone solve for thigh and shin, reusing Pose.plant's maths
    fake = dict(bones=L["bones"], contact=c.head(L["bones"][2]), tip=None)
    keep = c.legs[n]
    c.legs[n] = fake
    s = p.plant(n, joint)
    c.legs[n] = keep
    p.world[L["bones"][2]] = R
    return s


def clips(c):
    def arms(p, u, up=0.0, open_=0.0, spread=0.0):
        for s, S in SIDE:
            p.turn(f"arm_{S}", x=0.75 * up + 0.04 * wave(u, 0.2 * s), y=-0.55 * s * spread)
            p.turn(f"wrist_{S}", x=0.35 * up, y=-0.6 * s * spread); p.turn(f"finger_{S}", x=0.75 * open_)

    def feel(p, u, n=1, k=1.0):
        for s, S in SIDE:
            for i in range(3):
                p.turn(f"feeler_{S}{i + 1}", x=0.16 * k * wave(n * u, 0.25 * s - 0.1 * i), y=0.20 * k * wave(n * u, 0.1 * s - 0.12 * i))

    def hold(p, off=None):
        return max(tip_plant(c, p, n, L["contact"] + (off(n, L) if off else 0)) for n, L in c.legs.items())

    def idle(p, u, t):
        p.shift("body", y=-0.012 + 0.003 * wave(u)); arms(p, u); feel(p, u, 2); return hold(p)
    add_clip(c, "idle", 3.0, idle, contacts=planted(c))

    def go(T, duty, lift, v=0.0, w=0.0, side=0.0):
        def f(p, u, t):
            p.shift("body", y=-0.015 + 0.004 * wave(4 * u)); p.turn("body", z=0.02 * wave(2 * u) - 0.15 * side * 0.1, x=0.012 * wave(2 * u, 0.2))
            arms(p, u, 0.12); feel(p, u, 1, 0.8)
            return walk_legs(c, p, u, T, duty, lift, v, w, side)
        return f
    for nm, T, v, w, sd in (("walk", 0.66, 0.35, 0, 0), ("walk_left", 0.66, 0.35, 0.4, 0), ("walk_right", 0.66, 0.35, -0.4, 0)):
        add_clip(c, nm, T, go(T, 0.60, 0.045, v, w), speed=v, turn=w, contacts=contacts(c, PH, 0.60), cycle="walk")
    for nm, sd in (("scuttle_right", 1.5), ("scuttle_left", -1.5)):
        add_clip(c, nm, 0.267, go(8 / 30, 0.52, 0.045, side=sd), side=sd, contacts=contacts(c, PH, 0.52), cycle="scuttle")
    for nm, sd in (("sidle_right", 0.45), ("sidle_left", -0.45)):
        add_clip(c, nm, 0.6, go(0.6, 0.60, 0.04, side=sd), side=sd, contacts=contacts(c, PH, 0.60), cycle="sidle")
    for nm, w in (("turn_left", 1.3), ("turn_right", -1.3)):
        add_clip(c, nm, 0.6, go(0.6, 0.60, 0.04, w=w), turn=w, contacts=contacts(c, PH, 0.60), cycle="turn")

    def threat(p, u, t):
        a = keys(t, (0, 0), (0.25, 1), (1.6, 1), (2.0, 0)); o = keys(t, (0.1, 0), (0.35, 1), (1.5, 1), (1.7, 0))
        p.shift("body", y=-0.012 + 0.035 * a, z=0.02 * a); p.turn("body", x=0.24 * a); arms(p, 0, 1.0 * a, o * (0.75 + 0.25 * wave(5 * u)), a)
        for s, S in SIDE: p.turn(f"feeler_{S}1", x=0.5 * a)
        return hold(p)
    add_clip(c, "threat", 2.0, threat, False, contacts=planted(c), events=[["claws_up", 0.25], ["click", 0.5]])

    def pinch(p, u, t):
        a = keys(t, (0, 0), (0.15, 1), (0.27, 0)); s = keys(t, (0.13, 0), (0.25, 1), (0.35, 1), (0.6, 0)); o = keys(t, (0, 0), (0.15, 1), (0.22, 1), (0.28, 0))
        p.shift("body", y=-0.012, z=0.02 * a - 0.04 * s); arms(p, 0, 0.5 * a + 0.15 * s, o, 0.3 * a)
        p.turn("wrist_R", y=-0.35 * s); p.turn("arm_R", y=0.25 * s)
        return hold(p)
    add_clip(c, "pinch", 0.6, pinch, False, contacts=planted(c), events=[["claw_open", 0.15], ["hit", 0.28]])

    def feed(p, u, t):
        p.shift("body", y=-0.02 + 0.003 * wave(2 * u)); p.turn("body", x=-0.06); feel(p, u, 1, 0.5)
        for s, S in SIDE:
            k = 0.5 + 0.5 * wave(2 * u, 0.25 * s)
            p.turn(f"arm_{S}", x=-0.16 + 0.24 * k); p.turn(f"wrist_{S}", y=0.45 * s * k, x=0.25 * k); p.turn(f"finger_{S}", x=0.4 * (1 - k))
        return hold(p)
    add_clip(c, "feed", 2.4, feed, contacts=planted(c))

    def tuck(p, k):
        """The shell drops flat to the rock and the claws fold across the front."""
        k = ease(k)
        p.shift("body", y=-0.012 - 0.150 * k); arms(p, 0)
        for s, S in SIDE:
            p.turn(f"arm_{S}", x=-0.25 * k, y=0.35 * s * k); p.turn(f"wrist_{S}", y=0.7 * s * k)
            p.turn(f"feeler_{S}1", x=-0.45 * k, y=-1.3 * s * k); p.turn(f"feeler_{S}2", x=-0.3 * k, y=-0.7 * s * k)
        return hold(p, lambda n, L: L["contact"] * v3(1, 0, 1) * 0.06 * k)
    add_clip(c, "tuck", 0.5, lambda p, u, t: tuck(p, u), False, end="tucked", events=[["shell_down", 0.45]])
    add_clip(c, "tucked", 3.0, lambda p, u, t: tuck(p, 1))
    add_clip(c, "untuck", 1.4, lambda p, u, t: tuck(p, 1 - u), False, start="tucked", reverse_of="tuck")

    def collapse(p, u, t):
        k = keys(t, (0, 0), (0.9, 1))
        p.shift("body", y=-0.012 - 0.145 * k); p.turn("body", z=0.05 * k); arms(p, 0, 0.30 * k); p.turn("feeler_L1", x=-0.45 * k); p.turn("feeler_R1", x=-0.5 * k)
        return hold(p, lambda n, L: L["contact"] * v3(1, 0, 1) * 0.10 * k)
    add_clip(c, "collapse", 1.1, collapse, False, end="dead", fade=0.4, events=[["ground", 0.85]])


def paint(V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 5, 3), noise(V, 14, 4)
    shell = np.clip((y - 0.275) / 0.05, 0, 1) * (np.hypot(x / 0.3, (z - .02) / 0.215) < 1.06)
    col = mix(PALE, AMBER, np.clip(0.30 + 0.45 * n1 + 0.35 * n2, 0, 0.8) * (0.35 + 0.65 * shell))
    col = mix(col, MOSS, np.clip(0.9 * n1 + 0.4 * n2 - 0.1, 0, 1) * shell * 0.8)
    return dict(col=col, rough=0.50 + 0.15 * shell, bump=0.9)


DETAIL = dict(cells=60, folds=35, depth=0.005, cell_mix=0.8, fold_mix=0.7, dirt=0.6, blotch=14, blotch_mix=0.4)
