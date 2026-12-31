"""Gas drifter: a ribbed living balloon, 16 m long, that grazes the cloud tops of Ondra.

Long side fins row it along: the ripple runs from front to back. Feeding threads hang below and
trail behind. When it is frightened it dumps gas and drops out of reach.
"""
from kit import *

CREAM, TAN, VIOLET, RUSTY = srgb("#D8C4A2"), srgb("#A87C56"), srgb("#5B4A5E"), srgb("#7A4632")
FN, TN = 7, 6                                    # fin joints per side, joints per thread
RX, RY, RZ = 2.7, 2.35, 6.2


def build():
    c = Creature("gas_drifter", 0.085, 24000, 5)
    c.meta["size"] = 16.0
    c.meta["glow"] = (1.0, 0.62, 0.32)
    c.spread = 20
    B = c.bone
    B("body", "root", (0, 0, 0)); B("bag", "body", (0, 0.2, 0))
    B("head", "body", (0, -0.55, -5.6)); B("mouth", "head", (0, -1.0, -6.5))
    B("tail", "body", (0, -0.1, 5.2)); B("rudder", "tail", (0, 0.05, 7.0))
    c.blob("bag", (0, 0.35, -0.3), (RX, RY, RZ), 0.6)
    c.blob("bag", (0, 1.05, -1.2), (1.9, 1.95, 3.9), 0.8)
    c.tube(["tail", "rudder"], [(0, 0.05, 4.6), (0, 0.08, 7.0), (0, 0.15, 8.6)], [1.25, 0.45, 0.12], 0.9)
    c.blob("head", (0, -0.62, -5.9), (1.15, 0.85, 1.25), 0.7)
    c.blob("body", (0, -1.75, -0.8), (1.05, 0.65, 4.2), 0.5)                # keel holds the organs
    for s in (-1, 1):
        for i in range(4):                                                   # a row of small light-sensing pits
            z = -5.75 + 0.46 * i
            q = v3(s * (1.22 + 0.30 * i), -0.72 - 0.02 * i, z)
            c.ball("head", q, 0.085 - 0.008 * i, srgb("#120C0A"), 0.06)
        for i in range(9):                                                   # keel vents
            c.blob("body", (0.80 * s, -1.72, -3.6 + 0.72 * i), (0.22, 0.13, 0.20), 0.12, None, -1)
    c.blob("head", (0, -0.98, -6.95), (0.92, 0.24, 0.85), 0.12, None, -1)     # open mouth
    for i in range(11):                                                      # ribs press through the skin
        z = -4.7 + 0.94 * i
        k = math.sqrt(max(0, 1 - ((z + 0.3) / RZ) ** 2))
        for a in np.linspace(-0.7, math.pi + 0.7, 22):
            c.blob("bag", (math.cos(a) * RX * k * 0.985, 0.35 + math.sin(a) * RY * k * 0.985, z), (0.17, 0.17, 0.11), 0.22)
    for s, S in ((-1, "L"), (1, "R")):                                       # rowing fins
        zf = np.linspace(-4.2, 4.2, FN)
        root = lambda z: v3(s * RX * math.sqrt(max(0.02, 1 - ((z + 0.3) / RZ) ** 2)) * 0.93, -0.35, z)
        fb = [B(f"fin_{S}{i + 1}", "body", root(z)) for i, z in enumerate(zf)]
        tb = [B(f"fintip_{S}{i + 1}", fb[i], root(z) + v3(1.15 * s, -0.12, 0.25)) for i, z in enumerate(zf)]
        us, vs = np.linspace(-0.45, FN - 0.55, 46), np.linspace(-0.06, 1, 11)
        G, Wt, C, Gl = [], [], [], []
        for u in us:
            uc = min(max(u, 0), FN - 1 - 1e-6); i = int(uc); f = uc - i
            z = -4.2 + 8.4 * u / (FN - 1)
            t = (u + 0.45) / (FN - 0.1)
            W_ = 2.5 * math.sin(math.pi * min(max(t, 0.0), 1)) ** 0.55 * (0.75 + 0.35 * t) * (1 + 0.035 * math.sin(u * 14))
            row, wr, cr, gr = [], [], [], []
            for v in vs:
                row.append(root(z) + v3(s * W_ * v, -0.24 * v * v, 0.62 * v * v * (0.6 + t)))
                o = min(max((v * W_ - 0.6) / 1.1, 0), 1)
                o = o * o * (3 - 2 * o)
                w = {}
                for j, fj in ((i, 1 - f), (i + 1, f)):
                    w[fb[j]] = fj * (1 - o); w[tb[j]] = fj * o
                wr.append(w)
                vein = abs(math.sin(u * 7)) ** 8
                cr.append(mix(mix(TAN, VIOLET, v), RUSTY, 0.6 * vein)); gr.append(0.35 * vein * v)
            G.append(row); Wt.append(wr); C.append(cr); Gl.append(gr)
        c.sheet(G, Wt, C, 0.05, 0.45, 0.4, Gl)
    r = c.rng
    for k in range(10):                                                      # feeding threads
        s = -1 if k % 2 else 1
        z = -3.7 + 0.66 * k
        y0 = -1.75 - 0.65 * math.sqrt(max(0, 1 - ((z + 0.8) / 4.2) ** 2 - 0.16)) + 0.22
        L = 1.05 - 0.05 * abs(k - 4) + r.uniform(-0.1, 0.1)
        pts = [v3(0.42 * s, y0, z) + v3(0.05 * s * i, -L * i, 0.34 * i) for i in range(TN + 1)]
        ch = c.chain(f"thread{k + 1}_", "body", pts[:TN])
        rad = [0.105 * (1 - i / (TN + 0.6)) ** 1.1 + 0.012 for i in range(TN + 1)]
        # one smooth skin per thread, shared between neighbouring joints
        V, T, wt, col, gl = [], [], [], [], []
        m = 5 * TN
        for a in range(m + 1):
            q = a / 5; i = min(int(q), TN - 1); f = q - i
            p = pts[i] * (1 - f) + pts[i + 1] * f
            rr = (rad[i] * (1 - f) + rad[i + 1] * f) * (1 + 0.32 * (a % 3 == 0))
            for h in range(7):
                an = 2 * math.pi * h / 7
                V.append(p + v3(math.cos(an) * rr, 0, math.sin(an) * rr))
                b = 0.5 + 0.5 * f if f < 1 else 1
                prev = ch[max(i - 1, 0)]
                wt.append({ch[i]: b, prev: 1 - b} if prev != ch[i] else {ch[i]: 1.0})
                col.append(mix(TAN * 0.8, VIOLET, q / TN)); gl.append(0.8 if a % 6 == 3 and a > 6 else 0.0)
        for a in range(m):
            for h in range(7):
                A, B_, C_, D_ = a * 7 + h, a * 7 + (h + 1) % 7, a * 7 + h + 7, a * 7 + (h + 1) % 7 + 7
                T += [(A, B_, D_), (A, D_, C_)]
        for h in range(1, 6):
            T += [(0, h + 1, h), (m * 7, m * 7 + h, m * 7 + h + 1)]
        c.part(V, T, wt, np.array(col), 0.4, 0.2, np.array(gl))
    for i in range(34):                                                      # comb inside the mouth strains the cloud
        x = 0.80 * (i / 16.5 - 1)
        z = -6.72 + 0.50 * (x / 0.8) ** 2
        c.horn("mouth", [(x, -0.74, z), (x, -0.98, z - 0.03), (x, -1.20, z + 0.02)], [0.016, 0.014, 0.010], mix(TAN, RUSTY, 0.4), 5, 0.6, 0.2)
    clips(c)
    return c


def clips(c):
    fins = [(S, s, i) for s, S in ((-1, "L"), (1, "R")) for i in range(FN)]

    def bag(p, k):
        p.scale["bag"] = v3(1 + 0.035 * k, 1 + 0.045 * k, 1 + 0.008 * k)

    def threads(p, u, amp, trail=0.0, n=1):
        for k in range(10):
            for i in range(TN):
                p.turn(f"thread{k + 1}_{i + 1}", x=-trail * (0.8 if i == 0 else 0.12) + amp * wave(n * u, 0.13 * k - 0.11 * i), z=0.6 * amp * wave(n * u, 0.21 * k - 0.09 * i))

    def row(p, u, amp, n=1, waves=1.0, bias=(0, 0)):
        """Ripple from front (i=0) to back: later joints lag."""
        for S, s, i in fins:
            a = amp * (1 + bias[0 if s < 0 else 1])
            ph = -waves * i / (FN - 1)
            p.turn(f"fin_{S}{i + 1}", z=s * (a * wave(n * u, ph) + 0.05))
            p.turn(f"fintip_{S}{i + 1}", z=s * a * 0.9 * wave(n * u, ph - 0.16))

    def go(amp, trail, w=0.0, pitch=0.0):
        def f(p, u, t):
            bag(p, wave(u)); p.shift("body", y=0.16 * wave(u, 0.1)); p.turn("body", x=0.02 * wave(u, -0.1) + pitch, z=0.9 * w)
            row(p, u, amp, bias=(-2.0 * w, 2.0 * w)); threads(p, u, 0.09, trail)
            p.turn("tail", y=-1.4 * w + 0.04 * wave(u, 0.1)); p.turn("rudder", y=-1.8 * w + 0.07 * wave(u, -0.05)); p.turn("head", x=0.03 * wave(u, 0.3), y=0.8 * w)
            p.turn("mouth", x=0.05 * wave(2 * u))
        return f
    span = 8.4
    wv = lambda T: dict(wave=[f"fintip_R{i + 1}" for i in range(FN)], swim_wave=round(span / T, 3))
    for nm, w in (("drift", 0), ("drift_left", 0.10), ("drift_right", -0.10)):
        add_clip(c, nm, 5.0, go(0.36, 0.28, w), speed=1.6, turn=w, cycle="drift", **wv(5.0))
    for nm, w in (("flee", 0), ("flee_left", 0.16), ("flee_right", -0.16)):
        add_clip(c, nm, 2.0, go(0.55, 0.85, w), speed=4.2, turn=w, cycle="flee", **wv(2.0))

    def idle(p, u, t):
        bag(p, wave(u)); p.shift("body", y=0.22 * wave(u, 0.1)); row(p, u, 0.16); threads(p, u, 0.10, 0.0); p.turn("head", y=0.08 * wave(u, 0.4)); p.turn("rudder", y=0.06 * wave(u))
    add_clip(c, "idle", 8.0, idle, **wv(8.0))

    def feed(p, u, t):
        bag(p, wave(u)); p.shift("body", y=0.2 * wave(u, 0.1)); p.turn("body", x=-0.10); row(p, u, 0.22); threads(p, u, 0.20, 0.0, 2)
        p.turn("head", x=-0.12 + 0.08 * wave(u)); p.turn("mouth", x=0.35 * wave(3 * u))
    add_clip(c, "feed", 6.0, feed, **wv(6.0))

    def vent(p, u, t):
        k = keys(t, (0, 0), (0.7, 1), (2.6, 1), (4.0, 0)); d = keys(t, (0.4, 0), (1.6, 1), (4.0, 0))
        q = wave(0) ; bag(p, q - 5.5 * k); p.turn("body", x=-0.30 * d); row(p, 0, 0.16 * (1 - k))
        for S, s, i in fins: p.turn(f"fin_{S}{i + 1}", z=s * 0.85 * k)
        threads(p, 0, 0.10, -0.55 * d); p.turn("head", x=0.2 * d)
    add_clip(c, "vent", 4.0, vent, False, events=[["gas", 0.35], ["refill", 2.8]])

    def call(p, u, t):
        k = keys(t, (0, 0), (0.9, 1), (2.6, 1), (3.6, 0)); bag(p, 1.6 * k + 0.5 * k * wave(6 * u)); row(p, 0, 0.16 * (1 - 0.6 * k)); threads(p, 0, 0.10)
        p.turn("head", x=0.18 * k); p.turn("mouth", x=0.45 * k)
    add_clip(c, "call", 3.6, call, False, events=[["bag_full", 0.9], ["voice", 1.0]])

    def hurt(p, u, t):
        k = keys(t, (0, 0), (0.3, 1), (1.2, 0)); bag(p, -2.5 * k); row(p, 0, 0.16); threads(p, 0, 0.10, -0.3 * k); p.turn("body", z=0.10 * k)
    add_clip(c, "hurt", 1.2, hurt, False)

    def collapse(p, u, t):
        k = keys(t, (0, 0), (5.5, 1)); p.scale["bag"] = v3(1 - 0.22 * k, 1 - 0.50 * k, 1 - 0.05 * k); row(p, 0, 0.16 * (1 - k))
        for S, s, i in fins: p.turn(f"fin_{S}{i + 1}", z=s * 1.0 * k); p.turn(f"fintip_{S}{i + 1}", z=s * 0.4 * k)
        p.turn("body", x=-0.5 * k, z=0.35 * k); threads(p, 0, 0.10, -1.3 * k); p.turn("head", x=-0.3 * k)
    add_clip(c, "collapse", 6.0, collapse, False, end="dead", fade=1.0, events=[["limp", 5.0]])


def paint(V, N, W):
    x, y, z = V.T
    n1, n2 = noise(V, 0.10, 11), noise(V * v3(1, 1, 0.4), 0.35, 12)
    col = mix(CREAM, TAN, np.clip(0.35 - y / 4 + 0.35 * n1, 0, 1))
    rib = np.clip(np.cos(2 * math.pi * (z + 4.7) / 0.94), 0, 1) ** 4
    col = mix(col, RUSTY, 0.40 * rib * np.clip((y + 1.2) / 1.5, 0, 1))
    col = mix(col, VIOLET, np.clip((y - 1.6) / 1.4 + 0.3 * n2, 0, 0.75))
    col = mix(col, VIOLET * 0.8, 0.7 * np.clip((-1.35 - y) / 0.5, 0, 1))
    glow = 0.16 * rib * np.clip((-0.4 - y) / 1.0, 0, 1)
    return dict(col=col, rough=0.48, bump=0.75, glow=glow)


DETAIL = dict(cells=2.6, folds=1.4, depth=0.05, stretch=(1, 1, 0.5), cell_mix=0.35, fold_mix=0.9, dirt=0.35, blotch=0.7, blotch_mix=0.35)
