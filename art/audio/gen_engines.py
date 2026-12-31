"""Bank `engines`: the engine voices of the six makers besides Dray, whose own are in gen_ship.py.

Run: python gen_engines.py                 whole bank and engines.json
     python gen_engines.py harrow reef     only those makers, the others left as they are

Ships of one maker are pitched by their length, so pitch cannot tell makers apart. What does is rhythm,
how much is tone and how much is rush, and how rough it is. engine_check.py measures that.
"""
import json, sys
from multiprocessing import Pool
import numpy as np
import gen_ship as S
from gen_ship import buzz, chug, crackle, decay, env, filt, flow, hull, norm, pan, put, rattle, ring, slow, steepen, strike, sweep, thump, white
from tl_audio import OUT, SR, Bank, noise, rng, soft, t


def beat(T, f, name, loose=0.05, miss=0.0):
    """One impulse for each stroke of a slow engine. `loose` is how unevenly they come, `miss` how many fail."""
    n, r, x = round(f * T), rng("beat" + name), np.zeros(int(round(T * SR)))
    for i in range(n):
        if r.random() >= miss:
            x[int(((i + loose * r.standard_normal()) / n % 1) * len(x)) % len(x)] += r.uniform(0.6, 1.2)
    return x


def blow(hits, attack, tau):
    """A pulse of pressure at each impulse, circular."""
    k = (1 - np.exp(-t(len(hits) / SR) / attack)) * np.exp(-t(len(hits) / SR) / tau)
    y = np.fft.irfft(np.fft.rfft(hits) * np.fft.rfft(k), len(hits))
    return y / y.mean()


# Each gives mono parts of one ship at throttle u, 0 to 1. `s` is 1 for the main engines, more for the small lift engines.


def harrow(T, n, u, s):
    """Big slow strokes and loose iron: a quarry engine."""
    out = []
    for i, k in enumerate((1, 1.06)):
        nm = f"{n}{i}"
        hits = beat(T, (5.2 + 3.6 * u) * k * s ** 0.5, nm, 0.09)
        push = blow(hits, 0.012, 0.05)
        low = norm(flow(T, nm, [(44 * s, 0), (85 * s, 1), (160 * s, -3), (320, -9 + 4 * u), (800, -19 + 6 * u), (2000, -29 + 9 * u)], .2, 3))
        iron = norm(filt(ring(hits, [172 * s, 298 * s, 517, 905, 1490], 9, [1, 1, .7, .4, .15]), None, 1600))
        out.append(low * (0.12 + 0.9 * push) + 0.5 * iron)
    return out


def ostrell(T, n, u, s):
    """Four hard burners in a row, all in step: a dry, even snarl."""
    f = (31 + 17 * u) * s ** 0.5
    ph = 2 * np.pi * round(f * T) * t(T) / T + 1.1 * slow(T, n + "ph", 0.2, 5)
    out = []
    for i in range(4):
        nm = f"{n}{i}"
        teeth = np.exp(2.6 * np.sin(ph + 0.22 * i))
        rush = norm(flow(T, nm, [(110 * s, -3), (220 * s, 0), (440 * s, 0), (900, -4 + 3 * u), (1900, -12 + 6 * u), (3800, -23 + 9 * u)], .1, 4))
        out.append(np.tanh(1.1 * rush * teeth / teeth.mean()))
    saw = sum(np.sin(k * ph) / k ** 0.6 for k in range(2, 26))
    return [o + 0.3 * norm(filt(saw, 60, 1500)) for o in out]


def reef(T, n, u, s):
    """No strokes at all: long breaths through a wide soft throat, one side and then the other."""
    out = []
    for i, side in enumerate((0, np.pi)):
        nm = f"{n}{i}"
        breath = 0.5 + 0.5 * np.sin(2 * np.pi * round((0.32 + 0.3 * u) * T) * t(T) / T + side + 0.5 * slow(T, nm, 0, 0.3))
        air = noise(T, nm + "a", -3)
        closed, wide = (norm(ring(air, [v * s ** 0.5 for v in vs], 4.5, [1, .8, .35])) for vs in ((150, 290, 610), (235, 520, 1150)))
        out.append((closed * (1 - breath) + wide * breath) * (0.35 + (0.75 + 0.3 * u) * breath) + 0.25 * norm(filt(noise(T, nm + "l", -4), 40, 130)))
    return out


def finch(T, n, u, s):
    """A deep even chord, like a big organ pipe behind a wall, with hardly any roar."""
    f = 74 * s ** 0.6 * (0.92 + 0.16 * u)
    rush = norm(flow(T, n, [(90 * s, 0), (180 * s, -4), (360, -11), (900, -24 + 7 * u)], .1, 1))
    out = []
    for i, (k, g) in enumerate(((1, 1), (1.5, .75), (2, .6), (3, .24))):
        out.append(g * norm(buzz(T, f * k, f"{n}{i}", [1, .32, .13, .05], .35)) + (0.17 - 0.05 * u) * rush)
    return out


def volt(T, n, u, s):
    """One huge nozzle fed by a small fast pump: a thin high howl over a dry tearing rush, and little below."""
    f = (520 + 560 * u) * s ** 0.35
    pump = noise(T, n + "p", 0)
    howl = norm(ring(pump, [f, f * 1.503, f * 2.01, f * 3.02], 26, [1, .55, .35, .14])) * np.exp(0.25 * slow(T, n + "h", 3, 18))
    tear = norm(flow(T, n + "t", [(260, -8), (900, -6), (1900, -2 + 2 * u), (3800, -3 + 3 * u), (6500, -9 + 4 * u)], .15, 9))
    body = norm(flow(T, n + "b", [(70 * s, 0), (140 * s, -2)], .1, 2))
    return [0.95 * howl + (0.3 + 0.25 * u) * tear + 0.5 * body, 0.7 * howl + (0.45 + 0.25 * u) * np.roll(tear, SR // 3) + 0.5 * np.roll(body, SR // 5)]


def patch(T, n, u, s):
    """Three engines from three wrecks: one knocks, one buzzes and cuts out, one whines, and something is loose."""
    limp = beat(T, (8.3 + 4 * u) * s ** 0.5, n + "a", 0.16, 0.16)
    one = norm(flow(T, n + "a", [(60 * s, 0), (120 * s, 0), (300, -5), (900, -15 + 6 * u)], .2, 4)) * blow(limp, 0.006, 0.04)
    stop = 0.12 + 0.88 / (1 + np.exp(-9 * (slow(T, n + "cut", 0.4, 2.6) + 0.75)))
    two = norm(buzz(T, (47 + 21 * u) * s ** 0.5, n + "b", [.5, 1, .8, .9, .5, .6, .3, .25], 2.0)) * stop
    three = norm(ring(noise(T, n + "c", -1), [(330 + 160 * u) * s ** 0.4, (351 + 160 * u) * s ** 0.4], 30)) * np.exp(0.4 * slow(T, n + "c", 0.5, 5))
    loose = norm(filt(ring(blow(S.scatter(T, n + "l", 14, 0.5, 1.3), .002, .004) - 1, [640, 1170, 1930], 14, [1, .7, .4]), 200, 2200))
    pops = norm(ring(blow(np.abs(S.scatter(T, n + "pop", 1.6, 0.4, 0.6)), .004, .02) - 1, [95, 210, 420], 2.5, [1, .8, .5]))
    return [one + 0.3 * pops, 0.8 * two + 0.1 * loose, 0.5 * three + 0.16 * loose]


## Of each maker: its voice; how open to the outside air it is: how fast shocks form, how much it cracks, the highest note;
## what is left far off, as a band in Hz; and how loud it is beside a Dray, in decibels.
MAKERS = {
    "harrow": (harrow, .0004, .25, 5000, (34, 210), 1),
    "ostrell": (ostrell, .0003, .45, 8000, (45, 420), 1),
    "reef": (reef, .00005, .0, 2600, (90, 520), -4),
    "finch": (finch, .00005, .05, 3200, (55, 330), -3),
    "volt": (volt, .0002, .5, 11000, (260, 1100), 0),
    "patch": (patch, .0003, .35, 6500, (45, 520), 0),
}


def seated(parts):
    return pan([norm(p) for p in parts], np.linspace(-.5, .5, len(parts)))


def inside(fn, T, n, u, s, cut):
    """Through the frame, as in gen_ship, but drier, or every voice would take on the same hull."""
    x = seated(fn(T, n, u, s))
    return soft(norm(hull(x, cut * 3 ** u, 0.22)) * 0.28, 1.2)


def outside(name, T, n, u, s):
    fn, shock, cracks, cut, _, _ = MAKERS[name]
    x = norm(sum(norm(p) for p in fn(T, n, u, s)))
    air = norm(flow(T, n + "air", [(120 * s, 0), (260 * s, -1), (600, -5), (1500, -10), (3200, -17)], .2, 5))
    x = steepen(norm(x + (0.15 + cracks) * air), shock)
    if cracks:
        hits = np.abs(S.scatter(T, n + "hits", 60 + 260 * cracks, 0.75, 0.7))
        x = norm(x) + 0.55 * cracks * norm(blow(hits, 0.0002, 0.0014) - 1)
    return soft(filt(norm(x), 32, cut) * 0.22, 1.4)


def far(name, n):
    lo, hi = MAKERS[name][4]
    x = norm(filt(outside(name, 14, n, 0.85, 0.9), lo, hi, 1))
    return x * np.exp(0.28 * slow(14, n + "wind", 0, 0.8))


# How each lights and dies: seconds from the first valve to the burn, and what is heard on the way.
LIGHT = {"harrow": 2.3, "ostrell": 0.55, "reef": 1.9, "finch": 1.2, "volt": 2.4, "patch": 2.6}


def start(name, n):
    fn, at, T = MAKERS[name][0], LIGHT[name], round(LIGHT[name] + 4.6, 2)
    x, r = np.zeros(int(round(T * SR))), rng(n)
    knock = lambda f, w, when, g: put(x, hull(strike(f"{n}{when}", f, .8, .09, 1700) + w * thump(f"{n}t{when}", 66, .8, .06), 1500, .3), when, g)
    burn = sum(norm(p) for p in fn(T, n, 0.35, 1))
    slow_up = {"reef": 2.2, "finch": 2.6}.get(name, 0.12)
    rise = env(T, [(0, 0), (at, 0), (at + slow_up, 1.25 if slow_up < 1 else 1), (at + slow_up + .6, .85), (T - 1.0, .8), (T, 0)])
    x += 0.17 * norm(hull(sweep(burn, env(T, [(0, 120), (at, 120), (at + slow_up, 1500), (T, 800)])), 2200, .25)) * rise
    if name == "harrow":                                       # turned over by hand crank and air before it takes
        for i, w in enumerate((.1, .78, 1.32, 1.72, 2.02)): knock(120 + 7 * i, 1.0, w, .6 + .08 * i)
    elif name == "ostrell":
        for w in (.05, .17, .29, .41): knock(260, .4, w, .5)     # four valves in a row
    elif name == "volt":
        ph = 2 * np.pi * np.cumsum(env(T, [(0, 90), (at, 780), (T, 780)])) / SR
        x += .055 * (np.sin(ph) + .4 * np.sin(1.503 * ph)) * env(T, [(0, 0), (.4, .4), (at, 1), (at + .7, 0), (T, 0)]) * np.exp(.3 * slow(T, n + "w", 6, 30))
        knock(310, .3, .05, .4)
    elif name == "patch":                                      # two coughs, a rest, and then it catches
        for w, g in ((.35, .5), (.62, .35), (1.55, .6)):
            put(x, thump(f"{n}c{w}", 62, .7, .09, .5, 1.2), w, g); put(x, rattle(f"{n}r{w}", .6, 510, 26, .15), w + .04, .14)
        knock(205, .5, .04, .5); knock(150, .8, 1.35, .4)
    elif name == "reef":
        x += .10 * norm(ring(white(T, n + "in"), [170, 330, 640], 4)) * env(T, [(0, 0), (.9, 1), (at, .25), (at + 1, 0), (T, 0)])
    else:
        knock(150, .5, .06, .16)
    if slow_up < 1:
        put(x, thump(n + "light", 50, 1.3, .16, .5, .8), at, .3 if name == "volt" else .6)
    return soft(x * .6, 1.2)


def stop(name, n):
    fn, T = MAKERS[name][0], 6.5
    off = {"harrow": 1.6, "ostrell": .25, "reef": 2.6, "finch": 2.4, "volt": .3, "patch": .9}[name]
    x, r = np.zeros(int(round(T * SR))), rng(n)
    burn = sum(norm(p) for p in fn(T, n, 0.2, 1))
    die = env(T, [(0, 1), (.2, 1), (.2 + off * .5, .5), (.2 + off, .1), (.8 + off, 0), (T, 0)])
    x += .16 * norm(hull(sweep(burn, env(T, [(0, 900), (.2, 800), (.2 + off, 130), (T, 80)])), 1500, .25)) * die
    if name == "harrow":
        for i, w in enumerate((.9, 1.25, 1.7, 2.3)): put(x, hull(strike(f"{n}{w}", 128 - 5 * i, .8, .09, 1500) + thump(f"{n}t{w}", 58, .8, .06), 1300, .3), w, .5 - .08 * i)
    elif name == "volt":
        ph = 2 * np.pi * np.cumsum(env(T, [(0, 640), (.3, 640), (4.8, 70), (T, 60)])) / SR
        x += .05 * (np.sin(ph) + .4 * np.sin(1.503 * ph)) * env(T, [(0, 0), (.15, 1), (2.5, .5), (4.8, 0), (T, 0)]) * np.exp(.3 * slow(T, n + "w", 6, 30))
    elif name == "patch":
        for w, g in ((.55, .5), (1.4, .4), (1.62, .25)): put(x, thump(f"{n}c{w}", 64, .7, .08, .5, 1.2), w, g)
        put(x, rattle(n, 1.2, 480, 22, .35, 14), 1.65, .15)
    elif name == "ostrell":
        for w in (.3, .42, .54, .66): put(x, hull(strike(f"{n}{w}", 250, .6, .07, 1800), 1500, .3), w, .4)
    if name not in ("reef", "finch"):
        x += filt(white(T, n + "v"), 500, 2600, 1) * env(T, [(0, 0), (.5, 0), (.7, .07), (1.6, .03), (3.2, .005), (4.5, 0), (T, 0)])
        for at in np.cumsum(r.uniform(.2, .7, 8)) + 1.6:         # cooling metal
            if at < T - .4: put(x, strike(f"{n}k{at:.2f}", r.uniform(1100, 2300), .25, .035, 4000, .5, 6), at, .06 * r.uniform(.3, 1))
    return x


def misfire(n, i):
    """A charge that goes off late, in any maker's engine: a flat bang behind a wall, and the frame shaking after it."""
    r, x = rng(n), np.zeros(int(1.1 * SR))
    put(x, thump(n, r.uniform(48, 62), 1.0, .09, .6, 1.3), .01, 1)
    put(x, .5 * norm(filt(white(.4, n) * decay(.4, .001, .03), 120, 1500)) * .3, .012, 1)
    put(x, rattle(n, .7, r.uniform(380, 520), 30, .12, 7), .05, .16)
    return norm(hull(x, 1300, .3)) * .3


def grind(n):
    """A pump running on what is left of its bearings."""
    T = 10
    ph = np.exp(1.5 * np.sin(2 * np.pi * round(11.3 * T) * t(T) / T + 1.5 * slow(T, n, .2, 3)))
    x = norm(ring(noise(T, n, -1), [410, 733, 1210, 1890], 11, [1, .8, .5, .25])) * ph / ph.mean() * np.exp(.5 * slow(T, n + "g", .5, 6))
    return norm(hull(x, 1900, .3)) * .2


def jobs():
    for i in range(1, 5):
        yield f"engine/misfire.{i}", misfire, (f"misfire{i}", i), dict(bus="Ship", peak=-3, gain=-4)
    yield "engine/grind", grind, ("grind",), dict(bus="Ship", loop=True, rms=-23, peak=-2.5, gain=-4)
    for name, (fn, _, _, _, _, g) in MAKERS.items():
        cut = {"reef": 700, "finch": 600, "volt": 2600, "ostrell": 900, "patch": 850}.get(name, 520)
        lp = lambda bus, gain, radius=0.0: dict(bus=bus, loop=True, rms=-20, peak=-2.5, gain=gain + g, radius=radius)
        for part, u, gain in (("idle", 0.0, -6), ("mid", 0.5, -4), ("full", 1.0, -3)):
            yield f"{name}/engine_{part}", inside, (fn, 12, f"{name}{part}", u, 1.0, cut), lp("Ship", gain)
        yield f"{name}/lift_loop", inside, (fn, 10, name + "lift", 0.6, 1.45, cut), lp("Ship", -4)
        yield f"{name}/engine_out_near", outside, (name, 12, name + "near", 1.0, 1.0), lp("Outside", -5, 30)
        yield f"{name}/lift_out", outside, (name, 10, name + "liftout", 0.7, 1.45), lp("Outside", -6, 20)
        yield f"{name}/engine_out_far", far, (name, name + "far"), lp("Outside", -5, 250)
        yield f"{name}/engine_start", start, (name, name + "start"), dict(bus="Ship", peak=-2.5, gain=g)
        yield f"{name}/engine_stop", stop, (name, name + "stop"), dict(bus="Ship", peak=-3, gain=g)


def make(sid):
    part = Bank("engines")
    fn, args, kw = next((f, a, k) for i, f, a, k in jobs() if i == sid)
    x = fn(*args)
    S.save_loop(part, sid, x, kw) if kw.get("loop") else part.save(sid, x, **kw)
    return part.items


if __name__ == "__main__":
    bank, index, want = Bank("engines"), OUT / "engines.json", sys.argv[1:] or [*MAKERS, "engine"]
    if index.exists():
        bank.items = {k: v for k, v in json.loads(index.read_text()).items() if k.split("/")[0] not in want}
    with Pool() as pool:
        for items in pool.imap_unordered(make, [i for i, *_ in jobs() if i.split("/")[0] in want], chunksize=1):
            for sid, it in items.items():                    # takes of one sound are made apart
                if sid in bank.items: bank.items[sid]["files"] = sorted(bank.items[sid]["files"] + it["files"])
                else: bank.items[sid] = it
    bank.items = dict(sorted(bank.items.items()))
    bank.close()
