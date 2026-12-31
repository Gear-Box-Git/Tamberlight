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
    c = Creature("ice_eel", 0.0105, 26000, 4)
    c.meta["size"] = 5.4
    c.meta["glow"] = (0.35, 0.85, 1.0)
    c.meta["look"] = dict(grain="slick", grain_size=0.30, grain_depth=0.35, grain_shade=0.35, iris="#A9C7B4", iris_rim="#27404A", white="#8FA3A4",
                          iris_size=0.90, pupil=[0.58, 0.50], lid="#5E7680", through="#6FA7AC")
    B = c.bone
    P = [v3(0, 0, Z0 + (Z1 - Z0) * i / N) for i in range(N + 1)]
    B("body", "root", P[4])
    # two chains from the middle so the head can strike without the tail moving
    par = "body"
    front = [B(f"front{i + 1}", "body" if i == 0 else f"front{i}", P[3 - i]) for i in range(4)]
    back = [B(f"back{i + 1}", "body" if i == 0 else f"back{i}", P[5 + i]) for i in range(N - 5)]
    head = B("head", front[-1], P[0]); jaw = B("jaw", head, (0, -0.050, Z0 - 0.07))
    seg = front[::-1] + ["body"] + back                               # by position, neck to tail
    c.spine = seg
    c.tube(seg, P, [radius(i / N) for i in range(N + 1)], 0.07, (0.66, 1, 1))
    c.tube([head], [P[0], (0, 0.012, Z0 - 0.46)], [0.150, 0.080], 0.08, (0.92, 0.72, 1))
    c.blob(head, (0, 0.035, Z0 - 0.14), (0.125, 0.10, 0.19), 0.06)
    c.blob(head, (0, -0.088, Z0 - 0.33), (0.125, 0.045, 0.24), 0.02, None, -1)          # roof of the mouth
    c.gape, c.clench = 0.48, 0.12
    J, jr = c.ajar, rx(-c.gape)
    c.tube([jaw], [J((0, -0.090, Z0 - 0.03)), J((0, -0.076, Z0 - 0.45))], [0.088, 0.050], 0.03, (1, 0.55, 1))
    c.blob(jaw, J((0, -0.078, Z0 - 0.47)), (0.050, 0.027, 0.055), 0.02, jr)
    c.blob(jaw, J((0, -0.036, Z0 - 0.30)), (0.040, 0.018, 0.17), 0.02, jr, -1)
    c.loft(jaw, [J((0, -0.052, Z0 - 0.13)), J((0, -0.050, Z0 - 0.22)), J((0, -0.050, Z0 - 0.31)), J((0, -0.052, Z0 - 0.37))], [(0.010, 0.026), (0.013, 0.031), (0.011, 0.026), (0.006, 0.013)], PINK * 0.8, 16, 4, rough=0.2, detail=0.3)
    glass = lambda V, t: mix(mix(PINK, TOOTH, 0.5), TOOTH, t * 2)
    for s in (-1, 1):
        c.tube([head], [(0.030 * s, 0.092, Z0 - 0.36), (0.082 * s, 0.098, Z0 - 0.255), (0.098 * s, 0.075, Z0 - 0.16)], [0.014, 0.020, 0.016], 0.03)      # brow
        c.tube([head], [(0.105 * s, -0.036, Z0 - 0.12), (0.092 * s, -0.034, Z0 - 0.30), (0.056 * s, -0.034, Z0 - 0.475), (0.0, -0.030, Z0 - 0.520)], [0.018, 0.016, 0.012, 0.012], 0.02)    # upper lip
        c.tube([jaw], [J((0.078 * s, -0.056, Z0 - 0.12)), J((0.066 * s, -0.057, Z0 - 0.30)), J((0.040 * s, -0.060, Z0 - 0.49))], [0.014, 0.012, 0.010], 0.014)
        c.tube([head], [(0.030 * s, 0.046, Z0 - 0.500), (0.032 * s, 0.050, Z0 - 0.520)], [0.013, 0.010], 0.012)                                      # nose tubes
        for i in range(4):
            c.blob(seg[0], (0.118 * s, -0.02 - 0.012 * i, Z0 + 0.10 + 0.062 * i), (0.034, 0.066, 0.010), 0.014, rx(0.25), -1)
            c.blob(seg[0], (0.112 * s, -0.02 - 0.012 * i, Z0 + 0.072 + 0.062 * i), (0.022, 0.062, 0.015), 0.02, rx(0.25))                             # gill flap
        c.eye(head, (0.0815 * s, 0.056, Z0 - 0.245), 0.036, (s, 0.12, -0.30), 1, opening=(0.93, 0.80), lid=0.62, stick=((0.0815 * s, 0.056, Z0 - 0.245), -0.013, (s, 0.12, -0.30)), tint=0.65)
        for i in range(12):                                              # long clear teeth
            t = i / 11
            z, w = Z0 - 0.155 - 0.300 * t, 0.098 - 0.045 * t ** 1.4
            L = 0.036 + 0.044 * math.sin(math.pi * (0.25 + 0.75 * t)) * (1 if i % 2 else 0.5)
            c.horn(head, [(w * s, -0.030, z), (w * 1.02 * s, -0.045 - 0.5 * L, z - 0.003), (w * 0.94 * s, -0.045 - L, z + 0.012)], [0.0075, 0.0055, 0.0007], glass, 8, 0.10, 0, detail=0, thin=0.8)
            w = 0.070 - 0.033 * t ** 1.4
            c.horn(jaw, [J((w * s, -0.066, z + 0.013)), J((w * 1.02 * s, -0.050 + 0.4 * L, z + 0.010)), J((w * 0.95 * s, -0.050 + 0.75 * L, z + 0.022))], [0.0065, 0.0048, 0.0007], glass, 8, 0.10, 0, detail=0, thin=0.8)
        fin = B("fin_" + ("R" if s > 0 else "L"), seg[1], (0.12 * s, -0.05, P[1][2] + 0.05))
        # a rounded paddle on a fleshy root, its rays fanning out to a soft edge
        g, th, co = [], [], []
        nu, nv = 25, 12
        for u in np.linspace(-1, 1, nu):
            row, tr, cr = [], [], []
            ray = 0.5 + 0.5 * math.cos(u * 26)
            for v in np.linspace(-0.12, 1, nv):
                reach = 0.40 * (1 - 0.30 * u * u - 0.16 * u) * (1 + 0.02 * math.cos(u * 26))
                a = 0.62 + 0.42 * u                                       # each ray's own direction, swept back
                q = max(v, 0)
                row.append(c.head(fin) + v3(s * (reach * v * math.cos(a) * 0.95), -0.10 * q, 0.055 * u * (1 - 0.3 * q) + reach * v * math.sin(a)))
                tr.append((0.030 * (1 - q) ** 2 + 0.004 + 0.004 * ray * (1 - q)) * math.sqrt(max(0.03, 1 - u * u)))
                cr.append(mix(mix(MILK * 0.75, DEEP, q ** 0.8), MILK, 0.45 * ray * q))
            g.append(row); th.append(tr); co.append(cr)
        c.sheet(g, [[{fin: 1}] * nv] * nu, co, np.array(th), 0.22, 0.2, thin=np.tile(np.linspace(0.1, 1, nv), (nu, 1)), detail=0.4)
        for i in range(26):                                              # lit line: a clear bead in a dark cup
            t = 0.05 + 0.89 * i / 25
            b = seg[min(int(t * N), N - 1)]
            r, k = radius(t), 1.15 - t
            at = v3(0.66 * r * s, 0.10 * r, Z0 + (Z1 - Z0) * t)
            c.ring(b, at, (s, 0.12, 0), 0.0165 * k, 0.0055 * k, DEEP * 0.4, 1.0, 14, 6, rough=0.3, detail=0.2, stick=(at, -0.0055 * k))
            c.ball(b, at, np.array([0.008, 0.0165, 0.0165]) * k, srgb("#CFF3F5"), 0.08, 11, 1.0, detail=0, stick=(at, -0.003 * k))
    # one ribbon fin along the back and one under the belly; they meet round the tip of the tail
    def ribbon(sign, t0, amp, n):
        G, Wt, C, Th = [], [], [], []
        m = 7
        for u in np.linspace(t0, 1.0, n) ** 1.0:
            k = min(u * N, N - 1e-6)
            i = int(k)
            f = k - i
            w = {seg[i]: 1 - f, seg[min(i + 1, N - 1)]: f} if i + 1 < N else {seg[i]: 1}
            r = radius(u)
            ray = 0.5 + 0.5 * math.cos(u * 2 * math.pi * 44)
            start = min(1, (u - t0) / 0.12)
            h = amp * start ** 0.7 * (1 - 0.25 * u) * (1 + 0.05 * ray + 0.05 * math.sin(u * 41))
            z = Z0 + (Z1 - Z0) * u
            q = max(0, (u - 0.88) / 0.12)
            lean = 0.33 + (math.pi / 2 - 0.33) * q * q * (3 - 2 * q)      # upright along the back, straight aft at the tip
            row, cr, tr = [], [], []
            for v in np.linspace(0, 1, m):
                d = (h + 0.15 * r) * v
                row.append(v3(0.010 * math.sin(u * 60) * v * v, sign * (r * 0.85 * (1 - q) + d * math.cos(lean)), z + d * math.sin(lean)))
                cr.append(mix(mix(mix(MILK * 0.6, DEEP * 0.7, v), MILK * 1.1, 0.40 * ray * (0.3 + 0.7 * v)), srgb("#5FA9B4"), 0.45 * v ** 3))
                tr.append(0.016 * (1 - v) ** 2 + 0.0035 + 0.0045 * ray * (1 - v))
            G.append(row); Wt.append([w] * m); C.append(cr); Th.append(tr)
        c.sheet(G, Wt, C, np.array(Th), 0.22, 0.2, thin=np.tile(np.linspace(0.25, 1, m), (n, 1)), detail=0.4)
    ribbon(1, 0.16, 0.19, 230); ribbon(-1, 0.42, 0.13, 160)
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


def paint(c, V, N_, W):
    x, y, z = V.T
    n1, n2, n3 = noise(V, 0.9, 8), noise(V, 3.5, 9), noise(V, 11.0, 10)
    col = mix(MILK, DEEP, np.clip(0.5 + y / 0.16 + 0.35 * n1 + 0.12 * n3, 0, 1))
    # muscle seen through the skin: bands folded into arrowheads along the flank
    fold = z + 0.55 * np.abs(np.abs(y + 0.01) - 0.055) + 0.012 * n2
    band = np.clip(1.5 * np.cos(fold * 2 * math.pi / 0.12) - 0.55, 0, 1) * np.clip((z - Z0 - 0.35) / 0.2, 0, 1)
    col = mix(col, mix(MILK * 1.15, PINK, 0.25), 0.45 * band)
    ring = np.clip(1.6 * np.sin(z * 11 + 1.5 * n1) + 0.6 * n2 - 0.6, 0, 1)
    col = mix(col, DEEP * 0.6, 0.55 * ring * np.clip((y + 0.06) / 0.08, 0, 1))
    speck = np.clip(3 * noise(V, 14.0, 41) - 1.3, 0, 1) * np.clip((y + 0.02) / 0.05, 0, 1)
    col = mix(col, MILK * 1.2, 0.30 * speck)
    gut = np.exp(-((y + 0.085) / 0.03) ** 2) * (z > Z0 + 0.4) * (z < 0.6)
    col = mix(col, PINK * 0.9, 0.35 * gut)
    jw = W[:, c.order.index("jaw")] > 0.5
    S = np.where(jw[:, None], c.shut(V), V)
    M = np.where(jw[:, None], N_ @ rx(-c.gape), N_)
    head = np.clip((-z + Z0 + 0.05) / 0.2, 0, 1)
    col = mix(col, PINK, 0.22 * head * np.clip((0.0 - S[:, 1]) / 0.05, 0, 1))
    inside = (S[:, 2] < Z0 - 0.09) * np.where(jw, np.clip((M[:, 1] - 0.4) * 4, 0, 1), np.clip((-M[:, 1] - 0.35) * 4, 0, 1) * (S[:, 1] < -0.02)) * (np.abs(x) < 0.105)
    col = mix(col, PINK * 0.75, inside)
    slit = np.zeros(len(V))
    for i in range(4):
        slit = np.maximum(slit, np.exp(-((z - 0.25 * (y + 0.03) - (Z0 + 0.10 + 0.062 * i)) / 0.012) ** 2) * (np.abs(y + 0.02 + 0.012 * i) < 0.07) * (np.abs(x) > 0.05))
    col = mix(col, PINK * 0.35, 0.85 * slit)
    return dict(col=col, rough=0.24 + 0.08 * ring - 0.06 * inside, bump=0.5, detail=1 - 0.6 * inside, thin=0.12)


DETAIL = dict(cells=20, folds=9, depth=0.003, stretch=(1, 1, 0.35), cell_mix=0.15, fold_mix=0.8, dirt=0.18, blotch=3, blotch_mix=0.3)
