"""Bank `engines`: the engine voices of all seven makers.

Run: python gen_engines.py                 whole bank and engines.json
     python gen_engines.py harrow reef     only those makers, the others left as they are

Every engine is a low, smooth hum, because it is heard for hours. Next to nothing above 1 kHz aboard, and nothing that
flutters at 15 to 150 Hz, which is what grates. Makers differ in their chord, in how slowly the hum swells or throbs
and in how much soft air is in it. Never by pitch, which goes with the length of the ship. engine_check.py measures both.
"""
import json, sys
from multiprocessing import Pool
import numpy as np
import gen_ship as S
from gen_ship import apply, decay, env, filt, flow, hull, norm, pan, put, rattle, ring, slow, strike, sweep, thump, white
from tl_audio import OUT, SR, Bank, noise, rng, soft, t


def hum(T, f, name, amps, drift=0.25):
    """Harmonics of one shaft that turns very evenly. Nothing in it moves faster than about once a second."""
    ph = 2 * np.pi * round(f * T) * t(T) / T + drift * slow(T, name + "d", 0, 0.5)
    r = rng("hum" + name).uniform(0, 2 * np.pi, len(amps))
    return sum(a * np.sin((k + 1) * ph + r[k]) * np.exp(0.12 * slow(T, f"{name}h{k}", 0, 0.7)) for k, a in enumerate(amps))


def air(T, name, top, depth=0.15):
    """Soft rush with no edge to it."""
    return norm(filt(noise(T, name + "air", -4), 60, top, 2)) * np.exp(depth * slow(T, name + "airs", 0, 0.6))


def throb(T, rate, depth, name, loose=0.0):
    """A round swell, `rate` times a second: 1 at its height, 1 - depth between."""
    ph = 2 * np.pi * round(rate * T) * t(T) / T + loose * slow(T, name + "th", 0, rate / 3)
    return 1 - depth * (0.5 - 0.5 * np.cos(ph))


# Each gives mono parts of one ship at throttle u, 0 to 1. `s` is 1 for the main engines and 1.5, a fifth up, for the lift
# engines, so that both together are a chord. The note is the same at every throttle: the game pitches all layers as one,
# and throttle brings in more of the upper harmonics and more air.


def dray(T, n, u, s):
    """Four engines a hair out of tune with each other: a warm, round hum that slowly rolls."""
    return [hum(T, 55 * s + d, f"{n}{i}", [.7, 1, .8 + .1 * u, .2 + .22 * u, .06 + .12 * u]) + (.16 + .16 * u) * air(T, f"{n}{i}", 260 + 260 * u)
            for i, d in enumerate((-.25, -.08, .09, .33))]


def harrow(T, n, u, s):
    """The deepest: big slow engines, felt as a soft throb."""
    out = []
    for i in range(2):
        beat = throb(T, 1.7 + .6 * u, .7 - .1 * u + (.25 if s > 1 else 0), n, .5)
        out.append((hum(T, 41 * s, n, [.4, .8, 1.1, 1.05 + .1 * u, .16 + .14 * u]) + (.3 + .1 * u) * air(T, f"{n}{i}", 120 + 40 * u)) * beat)
    return out


def ostrell(T, n, u, s):
    """Dead even and taut: odd harmonics only, like a big transformer behind a wall."""
    return [hum(T, 62 * s, n, [.45, .03, 1.1, .03, .75 + .2 * u, .02, .2 + .16 * u], .05) + (.03 + .04 * u) * air(T, f"{n}{i}", 420, .05) for i in range(2)]


def reef(T, n, u, s):
    """More air than note: long soft breaths, one side and then the other."""
    out = []
    for i, side in enumerate((0, np.pi)):
        breath = .5 + .5 * np.sin(2 * np.pi * round(.25 * T) * t(T) / T + side + .4 * slow(T, f"{n}{i}", 0, .2))
        wind = norm(filt(noise(T, f"{n}{i}w", -3), 90, 300 + 200 * u, 2))
        out.append((wind * (.3 + .7 * breath)) + .33 * norm(hum(T, 49 * s, n, [.8, 1, .25])) * (1.1 - .4 * breath))
    return out


def finch(T, n, u, s):
    """A quiet open chord, clean as an organ pipe: root, fifth, octave and the fifth above."""
    f = 58 * s
    return [hum(T, f * k, f"{n}{i}", [1, .12], .4) * g + (.03 + .04 * u) * air(T, f"{n}{i}", 500)
            for i, (k, g) in enumerate(((3, .42 + .2 * u), (1.5, .85), (1, 1), (2, .75), (4, .16 + .16 * u)))]


def volt(T, n, u, s):
    """One great smooth nozzle: a purer, rounder note than the rest, that slowly swells, with a veil of air over it."""
    f = 47 * s
    swell = throb(T, .5, .35, n, .3)
    return [hum(T, f, n + "a", [.3, .06, .05, 1, .02, .05], .5) * swell + (.24 + .13 * u) * norm(filt(noise(T, n + "v", -1), 330, 650 + 250 * u, 2)),
            hum(T, f + .17, n + "b", [.3, .05, .05, .9, .02, .3 + .25 * u], .5) * swell[::-1] + (.24 + .13 * u) * norm(filt(noise(T, n + "w", -1), 330, 650 + 250 * u, 2))]


def patch(T, n, u, s):
    """Three engines from three wrecks that never agree: each hums its own note, and they wander in and out."""
    out = []
    for i, (f, r, amps) in enumerate(((58, .45, [.2, .9, .62, .25]), (76, .3, [1, .5, .5, .1]), (121, .7, [1, .15 + .15 * u, .2]))):
        out.append(norm(hum(T, f * s, f"{n}{i}", amps, .9)) * throb(T, r, .85, f"{n}{i}", 1.6) + (.12 + .13 * u) * air(T, f"{n}{i}", 420 + 200 * u))
    return out


## Of each maker: its voice; its rush of gas outside, in bands of Hz and dB; how much of that there is against its hum;
## the highest note out there; what is left far off, as a band in Hz; and how loud it is beside a Dray, in decibels.
MAKERS = {
    "dray": (dray, [(80, 0), (170, -1), (340, -8)], .65, 900, (40, 260), 0),
    "harrow": (harrow, [(55, 0), (100, -3)], .5, 420, (34, 170), 1),
    "ostrell": (ostrell, [(300, 0), (600, -4), (1100, -14)], .32, 1500, (45, 560), 0),
    "reef": (reef, [(170, -4), (330, 0), (560, -6)], .9, 900, (90, 480), -2),
    "finch": (finch, [(120, 0), (240, -4)], .12, 900, (50, 330), -2),
    "volt": (volt, [(520, -5), (900, 0), (1400, -6)], .42, 2000, (45, 800), -1),
    "patch": (patch, [(110, -3), (640, 0), (1000, -9)], .5, 1300, (45, 520), 0),
}


def loudness(x):
    """How loud it is to an ear, which hears little of the lowest notes: A-weighted, in dB."""
    f2 = np.fft.rfftfreq(len(x), 1 / SR) ** 2
    a = 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2)) * 1.259
    return 20 * np.log10(apply(x, a).std())


def seated(parts):
    return pan([norm(p) for p in parts], np.linspace(-.5, .5, len(parts)))


def inside(fn, T, n, u, s):
    """Through the frame: a dull hum, deeper than the same engine in the open and with nothing bright left in it."""
    return filt(seated(fn(T, n, u, s * 0.82)), 34, 195 + 45 * u, 3)


def outside(name, T, n, u, s):
    """In the open there is a rush of burning gas round the hum, a wide soft one with no crackle."""
    fn, bands, rush, cut, _, _ = MAKERS[name]
    x = norm(sum(norm(p) for p in fn(T, n, u, s)))
    gas = norm(flow(T, n + "gas", [(f * s ** 0.5, level) for f, level in bands], .12, 1))
    swell = filt(np.abs(x), None, 4)                          # the gas swells with the hum
    gas = norm(gas * swell / swell.mean())
    return filt(x + rush * gas, 32, cut)


def far(name, n):
    lo, hi = MAKERS[name][4]
    return norm(filt(outside(name, 14, n, 0.85, 1.0), lo, hi, 1)) * np.exp(0.2 * slow(14, n + "wind", 0, 0.6))


# How each lights and dies: seconds from the first valve to the burn, and what is heard on the way.
LIGHT = {"dray": 1.6, "harrow": 2.3, "ostrell": 0.55, "reef": 1.9, "finch": 1.2, "volt": 2.4, "patch": 2.6}


def start(name, n):
    fn, at, T = MAKERS[name][0], LIGHT[name], round(LIGHT[name] + 4.6, 2)
    x, r = np.zeros(int(round(T * SR))), rng(n)
    knock = lambda f, w, when, g: put(x, hull(strike(f"{n}{when}", f, .8, .09, 1700) + w * thump(f"{n}t{when}", 66, .8, .06), 1500, .3), when, g)
    burn = sum(norm(p) for p in fn(T, n, 0.35, 1))
    slow_up = {"reef": 2.2, "finch": 2.6}.get(name, 0.12)
    rise = env(T, [(0, 0), (at, 0), (at + slow_up, 1.25 if slow_up < 1 else 1), (at + slow_up + .6, .85), (T - 1.0, .8), (T, 0)])
    x += 0.17 * norm(hull(sweep(burn, env(T, [(0, 120), (at, 120), (at + slow_up, 1500), (T, 800)])), 2200, .25)) * rise
    if name == "dray":                                         # three valves
        for w, f in ((.05, 190), (.33, 150), (.5, 215)): knock(f, .7, w, .4)
    elif name == "harrow":                                     # turned over by hand crank and air before it takes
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
    return filt(soft(x * .6, 1.2), None, 700, 1)


def stop(name, n):
    fn, T = MAKERS[name][0], 6.5
    off = {"dray": .9, "harrow": 1.6, "ostrell": .25, "reef": 2.6, "finch": 2.4, "volt": .3, "patch": .9}[name]
    x, r = np.zeros(int(round(T * SR))), rng(n)
    burn = sum(norm(p) for p in fn(T, n, 0.2, 1))
    die = env(T, [(0, 1), (.2, 1), (.2 + off * .5, .5), (.2 + off, .1), (.8 + off, 0), (T, 0)])
    x += .16 * norm(hull(sweep(burn, env(T, [(0, 900), (.2, 800), (.2 + off, 130), (T, 80)])), 1500, .25)) * die
    if name == "dray":
        for w, f in ((.35, 170), (.7, 205), (1.3, 145)): put(x, hull(strike(f"{n}{w}", f, .8, .09, 1500) + thump(f"{n}t{w}", 60, .8, .06), 1300, .3), w, .35)
    elif name == "harrow":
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
    return filt(x, None, 700, 1)


def misfire(n, i):
    """A charge that goes off late, in any maker's engine: a flat bang behind a wall, and the frame shaking after it."""
    r, x = rng(n), np.zeros(int(1.1 * SR))
    put(x, thump(n, r.uniform(48, 62), 1.0, .09, .6, 1.3), .01, 1)
    put(x, .5 * norm(filt(white(.4, n) * decay(.4, .001, .03), 120, 1500)) * .3, .012, 1)
    put(x, rattle(n, .7, r.uniform(380, 520), 30, .12, 7), .05, .16)
    return norm(hull(x, 1300, .3)) * .3


def grind(n):
    """A pump that no longer turns evenly, behind the wall."""
    T = 10
    ph = np.exp(.9 * np.sin(2 * np.pi * round(3.4 * T) * t(T) / T + 1.5 * slow(T, n, .2, 3)))
    x = norm(ring(noise(T, n, -1), [182, 296, 455], 6, [1, .8, .4])) * ph / ph.mean() * np.exp(.5 * slow(T, n + "g", .5, 6))
    return norm(hull(x, 700, .3)) * .2


def jobs():
    for i in range(1, 5):
        yield f"engine/misfire.{i}", misfire, (f"misfire{i}", i), dict(bus="Ship", peak=-3, gain=-4)
    yield "engine/grind", grind, ("grind",), dict(bus="Ship", loop=True, rms=-23, peak=-2.5, gain=-4)
    for name, (fn, _, _, _, _, g) in MAKERS.items():
        lp = lambda bus, gain, ear, radius=0.0: dict(bus=bus, loop=True, ear=ear, peak=-2.5, gain=gain + g, radius=radius)
        for part, u, gain, ear in (("idle", 0.0, -6, -42), ("mid", 0.5, -4, -40.5), ("full", 1.0, -3, -39)):
            yield f"{name}/engine_{part}", inside, (fn, 12, f"{name}{part}", u, 1.0), lp("Ship", gain, ear)
        yield f"{name}/lift_loop", inside, (fn, 10, name + "lift", 0.6, 1.5), lp("Ship", -4, -39)
        yield f"{name}/engine_out_near", outside, (name, 12, name + "near", 1.0, 1.0), lp("Outside", -5, -28, 30)
        yield f"{name}/lift_out", outside, (name, 10, name + "liftout", 0.7, 1.5), lp("Outside", -6, -28, 20)
        yield f"{name}/engine_out_far", far, (name, name + "far"), lp("Outside", -5, -31, 250)
        yield f"{name}/engine_start", start, (name, name + "start"), dict(bus="Ship", peak=-2.5, gain=g - 6)
        yield f"{name}/engine_stop", stop, (name, name + "stop"), dict(bus="Ship", peak=-3, gain=g - 6)


def make(sid):
    part = Bank("engines")
    fn, args, kw = next((f, a, k) for i, f, a, k in jobs() if i == sid)
    x = fn(*args)
    if kw.get("loop") and "ear" in kw:                       # a deep hum needs more level to sound as loud as a high one
        kw["rms"] = float(np.clip(kw.pop("ear") - loudness(norm(x)), -26, -16))
    # finer than other loops: nothing in a smooth hum hides a tick where it starts over
    S.save_loop(part, sid, x, kw, 10) if kw.get("loop") else part.save(sid, x, **kw)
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
