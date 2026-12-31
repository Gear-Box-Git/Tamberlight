"""Ice eel of the sea under Sill's crust: five metres, half clear, with a lit line down each side.

It swims by sending a bend from head to tail. The bend must travel backwards along the body or
the animal would be swimming in reverse, and the checker tests exactly that.
"""
from kit import *

N = 14
MILK, DEEP, PINK, TOOTH = srgb("#9FB4B6"), srgb("#2C3F4B"), srgb("#A8706B"), srgb("#E6E4DA")
Z0, Z1 = -1.75, 2.85


def radius(t):
    """Body half-height at t=0 (neck) to 1 (tail tip)."""
    return 0.205 * (0.62 + 0.38 * math.sin(math.pi * min(t * 2.1 + 0.12, 1) )) * (1 - t ** 2.6) + 0.012


def build():
    c = Creature("ice_eel", 0.0125, 26000, 4)
    c.meta["size"] = 5.4
    c.meta["glow"] = (0.35, 0.85, 1.0)
    B = c.bone
    P = [v3(0, 0, Z0 + (Z1 - Z0) * i / N) for i in range(N + 1)]
    B("body", "root", P[4])
    # two chains from the middle so the head can strike without the tail moving
    par = "body"
    front = [B(f"front{i + 1}", "body" if i == 0 else f"front{i}", P[3 - i]) for i in range(4)]
    back = [B(f"back{i + 1}", "body" if i == 0 else f"back{i}", P[5 + i]) for i in range(N - 5)]
    head = B("head", front[-1], P[0]); jaw = B("jaw", head, (0, -0.045, Z0 - 0.02))
    seg = front[::-1] + ["body"] + back                               # by position, neck to tail
    c.spine = seg
    c.tube(seg, P, [radius(i / N) for i in range(N + 1)], 0.07, (0.66, 1, 1))
    c.tube([head], [P[0], (0, 0.01, Z0 - 0.46)], [0.150, 0.075], 0.08, (0.92, 0.72, 1))
    c.blob(head, (0, 0.035, Z0 - 0.14), (0.125, 0.10, 0.19), 0.06)
    c.tube([jaw], [(0, -0.060, Z0 + 0.0), (0, -0.075, Z0 - 0.50)], [0.095, 0.052], 0.02, (1, 0.6, 1))
    c.blob(jaw, (0, -0.080, Z0 - 0.50), (0.052, 0.032, 0.06), 0.02)
    c.blob(jaw, (0, -0.043, Z0 - 0.42), (0.20, 0.013, 0.34), 0.012, rx(0.02), -1)   # mouth
    for s in (-1, 1):
        c.blob(head, (0.082 * s, 0.062, Z0 - 0.23), (0.045, 0.036, 0.06), 0.03)
        for i in range(4):
            c.blob(seg[0], (0.115 * s, -0.02 - 0.012 * i, Z0 + 0.10 + 0.062 * i), (0.03, 0.062, 0.010), 0.02, rx(0.25), -1)
        c.ball(head, (0.098 * s, 0.070, Z0 - 0.250), 0.030, srgb("#C9D6D2"), 0.04, pupil=((s, 0.1, -0.35), 0.72, srgb("#04080A")))
        for i in range(11):                                              # long clear teeth
            t = i / 10
            z, w = Z0 - 0.17 - 0.30 * t, 0.088 - 0.040 * t
            L = 0.045 + 0.050 * math.sin(math.pi * (0.25 + 0.75 * t)) * (1 if i % 2 else 0.6)
            c.horn(head, [(w * s, -0.022, z), (w * s, -0.022 - 0.6 * L, z + 0.004), (w * 0.93 * s, -0.022 - L, z + 0.018)], [0.0085, 0.006, 0.001], TOOTH, 6, 0.12, 0)
            c.horn(jaw, [(w * 0.80 * s, -0.062, z - 0.012), (w * 0.80 * s, -0.062 + 0.5 * L, z - 0.010), (w * 0.76 * s, -0.062 + 0.8 * L, z + 0.004)], [0.0075, 0.005, 0.001], TOOTH, 6, 0.12, 0)
        fin = B("fin_" + ("R" if s > 0 else "L"), seg[1], (0.12 * s, -0.05, P[1][2] + 0.05))
        g = [[c.head(fin) + v3(s * (0.36 * v * math.cos(0.5)), -0.10 * v, 0.30 * v + (u - 0.35) * 0.20 * (1 - 0.65 * v)) for v in np.linspace(-0.08, 1, 7)] for u in np.linspace(0, 1, 6)]
        c.sheet(g, [[{fin: 1}] * 7] * 6, [[mix(MILK * 0.8, DEEP, v) for v in np.linspace(0, 1, 7)]] * 6, 0.006, 0.25)
        for i in range(26):                                              # lit line
            t = 0.04 + 0.90 * i / 25
            k = t * N
            b = seg[min(int(k), N - 1)]
            r = radius(t)
            c.ball(b, (0.66 * r * 0.985 * s, 0.10 * r, Z0 + (Z1 - Z0) * t), (0.006, 0.013 * (1.15 - t), 0.020 * (1.15 - t)), srgb("#CFF3F5"), 0.2, 8, 1.0)
    # one ribbon fin along the back, round the tail and forward under the belly
    def ribbon(sign, t0, amp):
        us = np.linspace(t0, 1.0, 64)
        G, Wt, C = [], [], []
        for u in us:
            k = min(u * N, N - 1e-6)
            i = int(k)
            f = k - i
            w = {seg[i]: 1 - f, seg[min(i + 1, N - 1)]: f} if i + 1 < N else {seg[i]: 1}
            r = radius(u)
            h = amp * min(1, (u - t0) / 0.10) * (1 - 0.25 * u) * (1 + 0.05 * math.sin(u * 190))
            z = Z0 + (Z1 - Z0) * u
            G.append([v3(0, sign * (r * 0.85 + (h + 0.10 * r) * v), z + 0.35 * h * v + 0.16 * v * max(0, u - 0.86) / 0.14) for v in np.linspace(0, 1, 5)])
            Wt.append([w] * 5)
            C.append([mix(MILK * 0.7, DEEP * 0.8, v * 0.9) for v in np.linspace(0, 1, 5)])
        c.sheet(G, Wt, C, 0.007, 0.25)
    ribbon(1, 0.16, 0.19); ribbon(-1, 0.42, 0.13)
    clips(c)
    return c


def clips(c):
    seg = c.spine
    zs = np.array([c.head(b)[2] for b in seg])

    def bend(p, u, waves, amp0, amp1, length=1.0, turn=0.0, cycles=1):
        """Sideways wave x = A(s) sin(2pi(cycles*u - s/length)): the crest moves tailwards (+Z)."""
        L = Z1 - Z0
        def X(z):
            s = (z - Z0) / L
            A = amp0 + (amp1 - amp0) * np.clip(s, 0, 1) ** 1.6
            return A * np.sin(2 * math.pi * (cycles * u - s * waves / length)) + turn * (z - zs[4]) ** 2 / 2
        # each joint looks along the curve; the middle one carries the body
        ang = np.array([math.atan2(X(z + L / N) - X(z), L / N) for z in zs])
        i0 = seg.index("body")
        p.turn("body", y=ang[i0]); p.shift("body", x=float(X(zs[i0])))
        # towards the tail each segment points along +Z from its joint
        for i in range(i0 + 1, len(seg)):
            p.turn(seg[i], y=ang[i] - ang[i - 1])
        # the front chain hangs off the middle, so its joints sit at the segment's far end
        for i in range(i0 - 1, -1, -1):
            p.turn(seg[i], y=ang[i] - ang[i + 1])
        p.turn("head", y=-0.75 * ang[0])                                  # head stays on course

    def fins(p, u, a, sweep=0.0):
        for s, S in ((-1, "L"), (1, "R")):
            p.turn(f"fin_{S}", z=s * a * wave(u, 0.08 * s), y=-s * sweep)

    def swim(T, v, waves, a0, a1, w=0.0, sweep=0.0, gape=0.0):
        def f(p, u, t):
            bend(p, u, waves, a0, a1, 1.0, -w / max(v, 0.1)); fins(p, u, 0.22, sweep)
            p.turn("body", z=-0.25 * w); p.turn("jaw", x=-gape - 0.03 * (1 + wave(u)))
        return f
    wl = lambda v, T, waves: dict(wave=list(seg), swim_wave=round((Z1 - Z0) / waves / T, 3))
    for nm, w in (("swim", 0), ("swim_left", 0.35), ("swim_right", -0.35)):
        add_clip(c, nm, 1.8, swim(1.8, 1.6, 1.15, 0.06, 0.50, w), speed=1.6, turn=w, cycle="swim", **wl(1.6, 1.8, 1.15))
    for nm, w in (("dash", 0), ("dash_left", 0.6), ("dash_right", -0.6)):
        add_clip(c, nm, 0.6, swim(0.6, 6.0, 1.05, 0.07, 0.55, w, 0.7), speed=6.0, turn=w, cycle="dash", **wl(6.0, 0.6, 1.05))

    def idle(p, u, t):
        bend(p, u, 1.3, 0.04, 0.26, 1.0, 0.10); fins(p, u * 2, 0.35); p.shift("body", y=0.05 * wave(u, 0.2)); p.turn("jaw", x=-0.05 - 0.04 * wave(2 * u))
    add_clip(c, "idle", 5.0, idle, wave=list(seg), swim_wave=round((Z1 - Z0) / 1.3 / 5, 3))

    i0 = seg.index("body")

    def strike(p, u, t):
        k = keys(t, (0, 0), (0.55, 1), (0.72, 0)); s = keys(t, (0.55, 0), (0.72, 1), (0.95, 1), (1.6, 0)); j = keys(t, (0.35, 0), (0.64, 1), (0.74, 0))
        bend(p, 0, 1.3, 0.04, 0.26, 1.0, 0.10)
        for i, a in enumerate((0.55, 0.55, -0.60, -0.65)): p.turn(f"front{i + 1}", y=a * k)
        for i in range(1, 10): p.turn(f"back{i}", y=(0.12 if i < 5 else -0.16) * k)
        p.shift("body", z=0.35 * k - 1.0 * s); p.turn("head", x=0.35 * j, y=0.15 * k); p.turn("jaw", x=-0.95 * j); fins(p, 0, 0, 0.8 * (k + s))
    add_clip(c, "strike", 1.6, strike, False, events=[["coil", 0.5], ["jaw_open", 0.64], ["hit", 0.73]])

    def threat(p, u, t):
        k = keys(t, (0, 0), (0.6, 1), (1.9, 1), (2.5, 0)); j = keys(t, (0.4, 0), (0.8, 1), (1.7, 1), (2.1, 0))
        bend(p, 0, 1.3, 0.04, 0.26, 1.0, 0.10)
        for i, a in enumerate((0.40, 0.40, -0.45, -0.50)): p.turn(f"front{i + 1}", y=a * k)
        p.turn("head", y=0.12 * k * wave(2 * u), x=0.2 * j); p.turn("jaw", x=-0.75 * j); fins(p, 0, 0, -0.5 * k)
    add_clip(c, "threat", 2.5, threat, False, events=[["coil", 0.6], ["jaw_open", 0.8]])

    def hurt(p, u, t):
        k = keys(t, (0, 0), (0.15, 1), (0.6, 0)); bend(p, 0, 1.3, 0.04, 0.26, 1.0, 0.10)
        for i in range(4): p.turn(f"front{i + 1}", y=-0.3 * k)
        for i in range(1, 10): p.turn(f"back{i}", y=0.16 * k)
        p.turn("jaw", x=-0.5 * k)
    add_clip(c, "hurt", 0.6, hurt, False)

    def collapse(p, u, t):
        k = keys(t, (0, 0), (3.5, 1)); bend(p, 0, 1.3, 0.04, 0.26, 1.0, 0.10 + 0.12 * k)
        p.turn("body", z=2.7 * k, x=-0.10 * k); p.turn("jaw", x=-0.45 * k); fins(p, 0, 0, -0.4 * k)
    add_clip(c, "collapse", 4.0, collapse, False, end="dead", fade=1.0, events=[["limp", 3.0]])


def paint(V, N_, W):
    x, y, z = V.T
    n1, n2 = noise(V, 0.9, 8), noise(V, 3.5, 9)
    col = mix(MILK, DEEP, np.clip(0.5 + y / 0.16 + 0.35 * n1, 0, 1))
    ring = np.clip(1.6 * np.sin(z * 11 + 1.5 * n1) + 0.6 * n2 - 0.6, 0, 1)
    col = mix(col, DEEP * 0.6, 0.55 * ring * np.clip((y + 0.06) / 0.08, 0, 1))
    head = np.clip((-z + Z0 + 0.05) / 0.2, 0, 1)
    col = mix(col, PINK, 0.35 * head * np.clip((0.02 - y) / 0.05, 0, 1))
    return dict(col=col, rough=0.24 + 0.08 * ring, bump=0.7)


DETAIL = dict(cells=34, folds=14, depth=0.006, stretch=(1, 1, 0.35), cell_mix=0.35, fold_mix=0.8, dirt=0.35, blotch=3, blotch_mix=0.3)
