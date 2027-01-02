"""Cave crab: blind, pale and flat, with eight walking legs, two unequal claws and long feelers.

It faces -Z like everything else but prefers to walk sideways, so it has real sideways clips.
"""
from quad import *

PALE, AMBER, MOSS, NAIL = srgb("#B9AB97"), srgb("#8E5F38"), srgb("#4E4A3C"), srgb("#2A211B")
SIDE = ((-1, "L"), (1, "R"))


HOLE = srgb("#3A2B22")
KNUCKLE = mix(PALE, AMBER, 0.65)


def carapace(c):
    """The upper shell: one lid with a thick turned-under rim, grooves between its regions, and grains."""
    r = c.rng
    grains = [(r.uniform(-0.26, 0.26), r.uniform(-0.17, 0.21), r.uniform(0.007, 0.014)) for _ in range(190)]
    na, nr = 110, 40

    def rim(a):
        """Outline, with blunt teeth along the front corners and a notched brow."""
        x, z = math.cos(a), math.sin(a)
        R = 1.0 + 0.03 * math.cos(2 * a)
        if z < 0.15:
            k = min(1, (0.15 - z) * 4) * min(1, max(0, (abs(x) - 0.30) * 5))
            R += 0.075 * k * abs(math.sin(a * 11)) ** 3
        R -= 0.10 * math.exp(-(x / 0.10) ** 2) * (z < 0) - 0.05 * math.exp(-((abs(x) - 0.2) / 0.08) ** 2) * (z < 0)
        return R

    def height(x, z):
        q = min(1.0, math.hypot(x / 0.315, (z - 0.02) / 0.225))
        y = 0.300 + 0.078 * (1 - q ** 2.6) ** 0.75
        # regions: middle, heart, and a gill chamber each side
        for cx, cz, w, h in ((0, -0.04, 0.085, 0.012), (0, 0.10, 0.06, 0.010), (0.155, 0.06, 0.085, 0.014), (-0.155, 0.06, 0.085, 0.014), (0.11, -0.10, 0.05, 0.007), (-0.11, -0.10, 0.05, 0.007)):
            y += 1.7 * h * math.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (w * w))
        groove = abs(z - 0.035 - 1.6 * (abs(x) - 0.06) ** 2 + 0.25 * abs(x))
        y -= 0.011 * math.exp(-(groove / 0.010) ** 2) * (abs(x) < 0.24)
        side = abs(abs(x) - 0.075 - 0.25 * max(0, z - 0.05))
        y -= 0.010 * math.exp(-(side / 0.009) ** 2) * (z > 0.02)
        for gx, gz, gr in grains:
            d = ((x - gx) ** 2 + (z - gz) ** 2) / (gr * gr)
            if d < 4: y += 0.75 * gr * math.exp(-1.6 * d)
        return y

    V, T, C = [], [], []
    # out over the top, round the lip, then back in underneath
    rows = [(q, None) for q in np.linspace(0.02, 1, nr) ** 0.8] + [(1.012, -0.007), (1.008, -0.018), (0.985, -0.026), (0.93, -0.027), (0.86, -0.020)]
    for q, under in rows:
        for j in range(na):
            a = 2 * math.pi * j / na
            R = 1 + (rim(a) - 1) * min(q, 1) ** 5
            x, z = 0.305 * q * R * math.cos(a), 0.02 + 0.215 * q * R * math.sin(a)
            y = height(x, z) if under is None else 0.299 + under
            V.append((x, y, z))
    for i in range(len(rows) - 1):
        for j in range(na):
            p, n = i * na + j, i * na + (j + 1) % na
            T += [(p, p + na, n + na), (p, n + na, n)]
    m = len(V)
    V.append((0, height(0, 0.02), 0.02))
    T += [(m, j, (j + 1) % na) for j in range(na)]
    # close it below, out of sight, so that it has an inside and an outside
    V.append((0, 0.27, 0.02)); T += [(m + 1, m - na + (j + 1) % na, m - na + j) for j in range(na)]

    def col(V):
        x, y, z = V.T
        q = np.hypot(x / 0.315, (z - 0.02) / 0.225)
        n1, n2 = noise(V, 5, 3), noise(V, 17, 4)
        h = np.array([height(a, b) for a, b in V[:, [0, 2]]])
        low = np.array([height(a, b) for a, b in V[:, [0, 2]] * 1.0]) - 0.300 - 0.078 * (1 - np.minimum(q, 1) ** 2.6) ** 0.75
        k = mix(PALE, AMBER, np.clip(0.38 + 0.40 * n1 + 0.30 * n2, 0, 0.85))
        k = mix(k, MOSS, np.clip(0.9 * n1 + 0.5 * n2 - 0.15, 0, 1) * 0.7)
        k = mix(k, HOLE, np.clip(0.30 - low / 0.008, 0, 1) * 0.8)
        k = mix(k, PALE * 1.15, np.clip(low / 0.018 - 0.75, 0, 1) * 0.75)
        return mix(k, mix(AMBER, NAIL, 0.5), np.clip((q - 0.93) / 0.07, 0, 1) * 0.75)
    c.part(V, T, "body", col, 0.42, 0.6, detail=1.0)


def bands(base, dark, ends=0.10):
    """Colour of one leg piece: darker and rougher at the joints, mottled between."""
    def f(V, t):
        n = noise(V, 16, 9)
        k = mix(base, AMBER, np.clip(0.25 + 0.5 * n, 0, 0.7))
        return mix(k, dark, np.clip(1 - np.minimum(t, 1 - t) / ends, 0, 1) * 0.7)
    return f


def limb(c, bone, a, b, r, bulge=1.25, end=1.12, sides=12, up=(0, 1, 0)):
    """One hard piece of a leg: narrow where it hangs in the joint, swollen, then a collar for the next one."""
    a, b = np.asarray(a), np.asarray(b)
    L = np.linalg.norm(b - a)
    at = lambda t: a + (b - a) * t
    r2 = lambda k: (r * k * 1.12, r * k * 0.90)
    c.loft(bone, [at(0.02), at(0.10), at(0.45), at(0.80), at(0.93), at(0.985)],
           [r2(0.62), r2(0.95), r2(bulge), r2(1.02), r2(end), r2(end * 0.93)], bands(PALE, mix(AMBER, NAIL, 0.5)), sides, 3, up, rough=0.42, bump=0.4, detail=0.9)
    # short stiff hairs and thorns along the upper edge
    f = frame(b - a, up)
    for k in range(4):
        t = 0.30 + 0.17 * k
        p = at(t) + f[:, 1] * r * 1.28
        c.horn(bone, [p - f[:, 1] * r * 0.35, p + f[:, 1] * r * 0.10 + f[:, 0] * r * 0.1, p + f[:, 1] * r * 0.45 + f[:, 0] * r * 0.4],
               [r * 0.24, r * 0.15, r * 0.02], mix(AMBER, NAIL, 0.5), 6, 0.4, 0.2)


def build():
    c = Creature("cave_crab", 0.0065, 9000, 3)
    c.meta["size"] = 1.0
    c.meta["look"] = dict(grain="shell", grain_size=0.10, grain_depth=0.55, grain_shade=0.55, iris="#B9AB97", iris_rim="#6B5B4C", lid="#B9AB97")
    B = c.bone
    B("body", "root", (0, 0.27, 0))
    c.blob("body", (0, 0.258, 0.02), (0.262, 0.066, 0.178), 0.03)
    c.blob("body", (0, 0.235, 0.0), (0.205, 0.060, 0.150), 0.03)
    c.blob("body", (0, 0.262, -0.158), (0.130, 0.046, 0.045), 0.03)
    for i in range(5):                                                        # breast plates between the legs
        for s in (-1, 1):
            c.blob("body", ((0.105 - 0.006 * i) * s, 0.192 + 0.004 * abs(i - 2), -0.095 + 0.050 * i), (0.075, 0.012, 0.021), 0.006, rz(0.22 * s))
    for i in range(6):                                                        # the tail, folded away under the belly
        c.blob("body", (0, 0.258 - 0.068 * math.sqrt(1 - ((0.115 - 0.030 * i) / 0.178) ** 2) - 0.012 * (i > 1), 0.135 - 0.030 * i), (0.052 - 0.006 * i, 0.012, 0.0165), 0.004)
    carapace(c)
    dark = mix(AMBER, NAIL, 0.6)
    for s, S in SIDE:
        for i, ang in enumerate((-0.62, -0.20, 0.22, 0.64)):
            d = v3(math.cos(ang) * s, 0, math.sin(ang))
            hip = v3(0, 0.255, 0.02) + d * v3(0.215, 0, 0.165)
            R = 0.95 + 0.10 * (i in (1, 2))
            pts = [hip, hip + d * 0.150 * R + v3(0, 0.125, 0), hip + d * 0.285 * R + v3(0, 0.010, 0), hip + d * 0.335 * R + v3(0, -0.255, 0)]
            n = f"{S}{i + 1}"
            bs = [B(f"{n}_thigh", "body", pts[0])]
            bs.append(B(f"{n}_shin", bs[0], pts[1])); bs.append(B(f"{n}_point", bs[1], pts[2]))
            c.loft("body", [hip - d * 0.055, hip - d * 0.02, hip + d * 0.004], [0.036, 0.040, 0.034], bands(PALE, dark), 12, 2, detail=0.9)     # socket
            for b, p, r in ((bs[0], pts[0], 0.027), (bs[1], pts[1], 0.021), (bs[2], pts[2], 0.0165)):                     # soft skin in the joints
                c.ball(b, p, r, KNUCKLE, 0.45, 10, detail=0.8)
            limb(c, bs[0], pts[0], pts[1], 0.025); limb(c, bs[1], pts[1], pts[2], 0.021, 1.15, 1.05)
            q = pts[2] * 0.6 + pts[3] * 0.4 + d * 0.012
            c.loft(bs[2], [pts[2] + v3(0, 0.008, 0), pts[2] * 0.86 + pts[3] * 0.14 + d * 0.008, q, pts[2] * 0.2 + pts[3] * 0.8 + d * 0.010, pts[3] + v3(0, 0.002, 0)],
                   [0.0125, 0.0185, 0.0150, 0.0085, 0.0022], lambda V, t: mix(mix(AMBER, PALE, 0.35), NAIL, np.clip(t * 1.35 - 0.25 + 0.2 * noise(V, 14, 5), 0, 1)),
                   14, 3, ridges=(5, 0.14), rough=0.35, bump=0.3, detail=0.5)
            c.leg(n, bs, pts[3])
        big = 1.0 if s > 0 else 0.72                                          # right claw is the crusher
        a = [v3(0.135 * s, 0.262, -0.150), v3(0.245 * s, 0.295, -0.255), v3(0.165 * s, 0.250, -0.360)]
        arm = [B(f"arm_{S}", "body", a[0])]
        arm.append(B(f"wrist_{S}", arm[0], a[1])); arm.append(B(f"claw_{S}", arm[1], a[2]))
        fg = B(f"finger_{S}", arm[2], a[2] + v3(0.012 * s, 0.018 * big, -0.075 * big))
        for b, p, r in ((arm[0], a[0], 0.030), (arm[1], a[1], 0.027), (arm[2], a[2], 0.024)):
            c.ball(b, p, r, KNUCKLE, 0.45, 14, detail=0.8)
        limb(c, arm[0], a[0], a[1], 0.031, 1.2, 1.08, 16); limb(c, arm[1], a[1], a[2], 0.029, 1.25, 1.05, 16)
        o = lambda x, y, z: a[2] + v3(x * s, y * big, z * big)
        hand = lambda V, t: mix(bands(PALE, dark, 0.06)(V, t), dark, np.clip((t - 0.80) / 0.2, 0, 1))
        c.loft(arm[2], [o(0.004, 0, -0.004), o(0, 0, -0.022), o(-0.004, -0.002, -0.060), o(-0.007, -0.006, -0.092), o(-0.009, -0.014, -0.112)],
               [0.020, (0.040 * big, 0.030 * big), (0.057 * big, 0.041 * big), (0.049 * big, 0.036 * big), (0.026 * big, 0.024 * big)], hand, 22, 4, rough=0.4, bump=0.5, detail=1.0)
        for k in range(5):                                                    # knuckles along the top of the hand
            p = o(0.004, 0.052 - 0.004 * abs(k - 2), -0.030 - 0.013 * k)
            c.horn(arm[2], [p - v3(0, 0.012 * big, 0), p + v3(0, 0.002, 0), p + v3(0, 0.008 * big, -0.004)], [0.009 * big, 0.006 * big, 0.0015], dark, 6, 0.4, 0.2)
        tip = lambda V, t: mix(mix(AMBER, PALE, 0.2), NAIL, np.clip(t * 1.3 - 0.15 + 0.2 * noise(V, 14, 5), 0, 1))
        low = [o(-0.008, -0.022, -0.088), o(-0.012, -0.030, -0.130), o(-0.018, -0.024, -0.168), o(-0.024, 0.003, -0.198)]
        c.loft(arm[2], low, [(0.024 * big, 0.026 * big), (0.018 * big, 0.019 * big), (0.012 * big, 0.013 * big), 0.0022], tip, 15, 5, ridges=(5, 0.10), rough=0.32, bump=0.3, detail=0.5)
        q = c.head(fg)
        w = lambda x, y, z: q + v3(x * s, y * big, z * big)
        high = [w(-0.010, 0.000, 0.010), w(-0.014, 0.014, -0.030), w(-0.022, 0.012, -0.076), w(-0.034, -0.013, -0.118)]
        c.loft(fg, high, [(0.022 * big, 0.020 * big), (0.019 * big, 0.018 * big), (0.0125 * big, 0.0125 * big), 0.0022], tip, 15, 5, ridges=(5, 0.10), rough=0.32, bump=0.3, detail=0.5)
        c.ball(fg, q + v3(-0.010 * s, 0.002, 0.004), 0.021 * big, KNUCKLE, 0.45, 14, detail=0.8)
        for k in range(5):                                                    # blunt teeth that meet when it shuts
            t = 0.22 + 0.15 * k
            for bone, line, up, r in ((arm[2], low, 1, 0.0075), (fg, high, -1, 0.0065)):
                j = min(int(t * 3), 2); g = t * 3 - j
                p = line[j] * (1 - g) + line[j + 1] * g + v3(0, up * (0.015 - 0.009 * t) * big, 0)
                c.ball(bone, p, np.array([0.9, 0.85, 1.25]) * r * big * (1.15 - 0.5 * t), mix(PALE, AMBER, 0.35), 0.3, 7, detail=0.2)
        f0 = [v3(0.050 * s, 0.290, -0.205), v3(0.105 * s, 0.375, -0.300), v3(0.170 * s, 0.400, -0.420), v3(0.235 * s, 0.370, -0.545)]
        fl = c.chain(f"feeler_{S}", "body", f0[:3])
        c.loft(fl, f0, [0.0072, 0.0050, 0.0034, 0.0012], lambda V, t: mix(mix(AMBER, PALE, 0.3), NAIL, 0.35 + 0.35 * np.sign(np.sin(t * 150))), 7, 20, rough=0.4, bump=0, detail=0.2)
        c.loft("body", [v3(0.046 * s, 0.284, -0.190), v3(0.049 * s, 0.288, -0.202), v3(0.052 * s, 0.292, -0.210)], [0.013, 0.014, 0.010], mix(PALE, AMBER, 0.4), 12, 3, detail=0.6)
        # mouth: two hinged covers, with feelers for food in front of them
        c.loft("body", [v3(0.024 * s, 0.272, -0.196), v3(0.026 * s, 0.252, -0.207), v3(0.024 * s, 0.228, -0.200), v3(0.018 * s, 0.208, -0.180)],
               [(0.007, 0.018), (0.009, 0.024), (0.009, 0.022), (0.006, 0.012)], bands(PALE, dark, 0.16), 16, 4, (0, 0, -1), detail=0.8)
        for i in range(3):
            m = v3((0.014 + 0.017 * i) * s, 0.256 - 0.004 * i, -0.214 + 0.007 * i)
            c.loft("body", [m, m + v3(0.004 * s, -0.006, -0.012), m + v3(0.002 * s, -0.024, -0.017), m + v3(-0.004 * s, -0.044, -0.008)], [0.0055, 0.0062, 0.0050, 0.0014], mix(PALE, AMBER, 0.45 + 0.1 * i), 8, 3, detail=0.4)
        # sightless eye buds, on short stalks in a notch of the brow
        e = v3(0.080 * s, 0.302, -0.200)
        c.loft("body", [e + v3(0, 0, 0.022), e + v3(0, 0.002, 0.004), e + v3(0.002 * s, 0.004, -0.008)], [0.010, 0.0085, 0.0095], mix(PALE, AMBER, 0.5), 12, 3, detail=0.6)
        c.eye("body", e + v3(0.003 * s, 0.005, -0.012), 0.0098, (0.35 * s, 0.25, -1), 3, lid=0)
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
    # Each way sideways, straight and coming round: sidle_right_left goes to the right while turning left.
    for nm, sd in (("scuttle_right", 1.5), ("scuttle_left", -1.5)):
        for way, w in (("", 0.0), ("_left", 0.6), ("_right", -0.6)):
            add_clip(c, nm + way, 0.267, go(8 / 30, 0.52, 0.045, w=w, side=sd), side=sd, turn=w, contacts=contacts(c, PH, 0.52), cycle="scuttle")
    for nm, sd in (("sidle_right", 0.45), ("sidle_left", -0.45)):
        for way, w in (("", 0.0), ("_left", 0.6), ("_right", -0.6)):
            add_clip(c, nm + way, 0.6, go(0.6, 0.60, 0.04, w=w, side=sd), side=sd, turn=w, contacts=contacts(c, PH, 0.60), cycle="sidle")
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


def paint(c, V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 5, 3), noise(V, 14, 4)
    col = mix(PALE * 1.05, AMBER, np.clip(0.10 + 0.30 * n1 + 0.25 * n2, 0, 0.6))
    # dark seams between the plates below
    seam = np.clip(np.cos((z + 0.095) / 0.050 * 2 * math.pi) * -1.6 - 0.5, 0, 1) * (y < 0.215) * (np.abs(x) > 0.05)
    col = mix(col, HOLE, 0.6 * seam)
    col = mix(col, HOLE, 0.5 * np.clip((y - 0.262) / 0.02, 0, 1))
    return dict(col=col, rough=0.48, bump=0.5, detail=0.7)


DETAIL = dict(cells=60, folds=30, depth=0.0025, cell_mix=0.8, fold_mix=0.5, dirt=0.35, blotch=14, blotch_mix=0.35)
