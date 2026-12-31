"""Bank `ship`: the Tern's engines, air on the hull, mechanisms, hull noises and cockpit warnings.

Run: python gen_ship.py                 whole bank and ship.json
     python gen_ship.py air/whistle     only ids that start so, the others left as they are

Every loop is built on a circle: periodic noise, periodic modulation and circular filters, so the last
sample runs into the first. See SPEC.md for the ids, check_bank.py for measurements.
"""
import json, sys
from multiprocessing import Pool
from multiprocessing.pool import ThreadPool
import numpy as np
from scipy import signal
from check_bank import decode, seam_jump
from tl_audio import OUT, SR, Bank, db, env, modes, noise, rng, soft, t

MAKERS = []


def sound(sid, bus="Ship", **kw):
    """Register fn(name) -> audio. sid 'x.1-4' makes four takes, calling fn(name, take)."""
    def add(fn):
        base, _, last = sid.partition(".1-")
        for i in range(1, int(last or 1) + 1):
            MAKERS.append((f"{base}.{i}" if last else sid, fn, (i,) if last else (), dict(bus=bus, **kw)))
        return fn
    return add


def loop(sid, bus="Ship", rms=-20, **kw):
    return sound(sid, bus, loop=True, rms=rms, peak=-2.5, **kw)


# --- circular building blocks ------------------------------------------------------------------

def apply(x, h):
    return np.fft.irfft((np.fft.rfft(x, axis=0).T * h).T, len(x), axis=0)


def filt(x, lo=None, hi=None, order=2):
    """Causal Butterworth, circular: no pre-echo on hits, no seam on loops."""
    w = np.fft.rfftfreq(len(x), 1 / SR)
    h = np.ones(len(w), complex)
    for fc, kind in ((lo, "high"), (hi, "low")):
        if fc:
            b, a = signal.butter(order, fc, kind, analog=True)
            h *= signal.freqs(b, a, w)[1]
    return apply(x, h)


def ring(x, freqs, q, amps=None, dry=0.0):
    """Parallel resonances, circular. Amps are for noise input, evened out for bandwidth."""
    w = np.fft.rfftfreq(len(x), 1 / SR)
    h = np.full(len(w), dry, complex)
    for i, f in enumerate(freqs):
        bw = f / q
        h += (1 if amps is None else amps[i]) * np.sqrt(300 / bw) * 1j * w * bw / (f * f - w * w + 1j * w * bw)
    return apply(x, h)


def slow(T, name, lo=0.0, hi=1.0):
    """Unit-ish smooth random modulation with content between lo and hi Hz, periodic, bounded at +-2."""
    n = int(round(T * SR))
    k0, k1 = max(1, int(np.ceil(lo * T))), max(2, int(hi * T))
    r, spec = rng("slow" + name), np.zeros(n // 2 + 1, complex)
    k = np.arange(k0, k1 + 1)
    spec[k] = (r.standard_normal(len(k)) + 1j * r.standard_normal(len(k))) / np.sqrt(k / k0) ** 0.5
    x = np.fft.irfft(spec, n)
    return 2 * np.tanh(x / x.std() / 2)


def flow(T, name, bands, depth=0.35, rate=1.5):
    """Turbulence: neighbouring noise bands [(centre Hz, dB)], each breathing on its own."""
    out = 0
    for i, (fc, level) in enumerate(bands):
        n = filt(noise(T, f"{name}{i}"), fc / 1.5, fc * 1.5, 1)
        out = out + n / n.std() * db(level) * np.exp(depth * slow(T, f"{name}am{i}", 0, rate * (1 + i / 3)))
    return out


def chug(T, f, name, jitter=0.6, sharp=2.0):
    """Uneven combustion pulse, mean about 1."""
    ph = 2 * np.pi * round(f * T) * t(T) / T + jitter * 2 * slow(T, name + "ph", 0.2, f / 4)
    x = np.exp(sharp * np.sin(ph)) * np.exp(0.3 * slow(T, name + "amp", 0.5, f / 2))
    return x / x.mean()


def buzz(T, f, name, amps, wobble=1.0):
    """Machine hum: harmonics of one wandering shaft, each with its own unsteady level."""
    ph = 2 * np.pi * round(f * T) * t(T) / T + wobble * (slow(T, name + "a", 0.1, 2) + 0.25 * slow(T, name + "b", 3, 25))
    return sum(a * np.sin((k + 1) * ph + k) * np.exp(0.35 * slow(T, f"{name}h{k}", 0.3, 9))
               for k, a in enumerate(amps))


def steepen(x, k):
    """Shock steepening: loud parts run ahead of quiet ones, so rises turn sharp, as in rocket crackle.
    k is in seconds per unit of standard deviation."""
    n = len(x)
    at = np.maximum.accumulate(np.arange(n) - k * SR * x / x.std())
    at += np.arange(n) * 1e-6
    return np.interp(np.arange(n), at, x, period=n)


def scatter(T, name, rate, spread=0.8, swell=0.0, gap=0.0):
    """Random impulses, circular. gap is a refractory time in seconds; swell clusters them."""
    n, r = int(round(T * SR)), rng("sc" + name)
    dens = np.exp(swell * slow(T, name + "den", 0.1, 4))
    times = np.sort(r.choice(n, int(rate * T), p=dens / dens.sum(), replace=False))
    if gap:
        keep, last = [], times[-1] - n
        for x in times:
            if x - last > gap * SR and (not keep or n - x + keep[0] > gap * SR): keep.append(x); last = x
        times = np.array(keep)
    x = np.zeros(n)
    x[times] = np.exp(spread * np.clip(r.standard_normal(len(times)), -3, 2)) * r.choice([-1, 1], len(times))
    return x


def norm(x):
    return x / x.std()


def pan(parts, spots):
    """Mix mono parts to stereo at -1..1."""
    return sum(np.outer(p, [np.cos((s + 1) * np.pi / 4), np.sin((s + 1) * np.pi / 4)]) for p, s in zip(parts, spots))


# --- one-shot building blocks --------------------------------------------------------------------

def put(buf, x, at, gain=1.0):
    i = int(at * SR)
    n = min(len(x), len(buf) - i)
    if n > 0: buf[i:i + n] += gain * x[:n]


def white(sec, name):
    return rng("w" + name).standard_normal(int(round(sec * SR)))


def decay(sec, attack, tau):
    tt = t(sec)
    return (1 - np.exp(-tt / attack)) * np.exp(-tt / tau)


def strike(name, f0, sec=0.8, damp=0.12, bright=2500, hard=0.5, n=14):
    """Metal knock: contact burst exciting stiff, inharmonic, well damped modes."""
    r = rng("st" + name)
    k = np.arange(n)
    f = f0 * (1 + 0.62 * k + 0.085 * k ** 2) * r.uniform(0.94, 1.06, n)
    a = r.uniform(0.35, 1, n) / (1 + (f / bright) ** 2) / (1 + 0.12 * k)
    d = damp * r.uniform(0.5, 1.2, n) / (1 + f / 900)
    x = modes(sec, f, d, a, name) * (1 - np.exp(-t(sec) / 0.0007))
    c = filt(white(sec, name) * decay(sec, 0.0004, 0.006), 150, bright * 1.6)
    return (x / np.abs(x).max() + hard * c / np.abs(c).max()) * (1 - (t(sec) / sec) ** 3)


def thump(name, f0, sec=0.8, tau=0.12, drop=0.35, dirt=0.4):
    """Body of a heavy hit: a falling low tone with soft noise around it."""
    tt = t(sec)
    ph = 2 * np.pi * np.cumsum(f0 * (1 + drop * np.exp(-tt / 0.03))) / SR
    x = np.sin(ph) + 0.45 * np.sin(1.83 * ph + 1) + 0.25 * np.sin(2.9 * ph + 2)
    n = filt(white(sec, name) * decay(sec, 0.002, tau * 0.7), f0 * 0.8, f0 * 5)
    return (x * decay(sec, 0.003, tau) + dirt * n / np.abs(n).max()) * (1 - (tt / sec) ** 3)


def rattle(name, sec, f0, rate=28, tau=0.25, n=9):
    """Loose fittings chattering to rest."""
    r, buf, at = rng("ra" + name), np.zeros(int(sec * SR)), 0.0
    for i in range(n):
        at += r.uniform(0.4, 1.6) / rate
        put(buf, strike(f"{name}{i % 4}", f0 * r.uniform(0.9, 1.15), 0.2, 0.03, 3000), at, np.exp(-at / tau) * r.uniform(0.3, 1))
    return buf


def sweep(x, cut):
    """Low-pass whose cutoff follows an envelope in Hz."""
    grid = np.geomspace(max(cut.min(), 30), cut.max() * 1.001, 9)
    pos = np.interp(np.log(cut), np.log(grid), np.arange(9))
    return sum(filt(x, None, g) * np.clip(1 - np.abs(pos - i), 0, 1) for i, g in enumerate(grid))


HULL = [58, 91, 137, 203, 288, 415, 590, 830]


def hull(x, cut=700, wet=0.5, q=5):
    """Heard through the ship's frame: the same warm resonances for everything inside."""
    y = ring(x, HULL, q, [1, 1, .95, .9, .75, .55, .4, .25])
    return filt((1 - wet) * x + wet * y * x.std() / (y.std() + 1e-12), 28, cut)


# --- engines ---------------------------------------------------------------------------------------

TUNE = [0.965, 0.992, 1.013, 1.041]              # four engines a little out of tune
CHAMBER = [74, 121, 176, 262, 391, 610]


def engine(T, name, i, u, size=1.0):
    """One rocket at throttle u 0..1: chamber tones in turbulence, chugging when low, roaring when high."""
    nm, k = f"{name}{i}", TUNE[i] * size * (0.92 + 0.13 * u)
    body = flow(T, nm + "b", [(48 * size, -4 + u), (90 * size, 0), (170 * size, -1 + u), (330, -6 + 3 * u),
                              (700, -13 + 6 * u), (1500, -21 + 9 * u), (3200, -30 + 13 * u)], 0.22 + 0.1 * (1 - u), 3)
    tone = ring(noise(T, nm + "t", -2), [f * k for f in CHAMBER], 17 - 6 * u, [.8, 1, .95, .7, .45, .3])
    pulse = chug(T, (13.7 + 9 * u) * TUNE[i], nm, 0.8, 1.3 - 0.8 * u)
    flutter = np.exp((0.12 + 0.13 * u) * slow(T, nm + "fl", 8, 60))
    return (norm(body) * (0.75 + 0.35 * u) + norm(tone) * (1.2 - 0.35 * u) * pulse) * flutter * np.exp(0.12 * slow(T, nm + "sl", 0, .7))


def inside(T, name, u, size=1.0, cut=None):
    parts = [engine(T, name, i, u, size) for i in range(4)]
    x, cut = pan(parts, [-0.45, -0.15, 0.15, 0.45]), cut or 400 * 3 ** u
    leak = np.stack([norm(flow(T, name + s, [(500, 0), (1000, -4), (2200, -10)], .25, 3)) for s in "lr"], 1)   # hiss through the frame
    return norm(hull(x, cut, 0.5 - 0.15 * u)) + (.02 + .02 * u) * leak


@loop("dray/engine_idle", gain=-6)
def _(n): return inside(16, n, 0.0)


@loop("dray/engine_mid", gain=-4)
def _(n): return inside(16, n, 0.5)


@loop("dray/engine_full", gain=-3)
def _(n): return soft(norm(inside(16, n, 1.0)) * 0.3, 1.2)


@loop("dray/lift_loop", gain=-4)
def _(n): return inside(12, n, 0.6, 1.45, 1000)


def crackle(T, name, base, shock, cut):
    """Open-air jet: roar steepened into shocks, with bursts of sharp one-sided cracks on top."""
    roar = norm(sum(engine(T, name, i, 1.0, base) for i in range(4)))
    jet = norm(flow(T, name + "j", [(110 * base, 0), (230 * base, 0), (480 * base, -3), (1000, -8), (2200, -14)], 0.25, 5))
    x = steepen(norm(roar + 0.9 * jet), shock)
    hits = np.abs(scatter(T, name + "h", 170, 0.75, 0.7))
    blip = np.exp(-t(T) / 0.0011) - 0.35 * np.exp(-t(T) / 0.0032)
    hits = np.fft.irfft(np.fft.rfft(hits) * np.fft.rfft(blip), len(hits))
    return filt(norm(x + 0.32 * norm(hits) * np.exp(0.4 * slow(T, name + "hs", 0.3, 12))), 32, cut)


@loop("dray/engine_out_near", "Outside", radius=30, gain=-5)
def _(n): return soft(crackle(16, n, 1.0, 0.00035, 7000) * 0.22, 1.5)


@loop("dray/lift_out", "Outside", radius=20, gain=-6)
def _(n): return soft(crackle(12, n, 1.45, 0.00025, 8000) * 0.22, 1.5)


@loop("dray/engine_out_far", "Outside", radius=250, gain=-5)
def _(n):
    x = norm(filt(crackle(16, n, 0.85, 0.0006, 900), 40, 230, 1))
    return x * np.exp(0.28 * slow(16, n + "wind", 0, 0.8) + 0.12 * slow(16, n + "w2", 1, 6))


@sound("dray/engine_start", peak=-2)
def _(n):
    T = 6.5
    x, tt, r = np.zeros(int(T * SR)), t(T), rng(n)
    for at, f, g in ((0.04, 210, .5), (0.31, 165, .6), (0.47, 240, .35)):          # valves opening
        put(x, hull(strike(f"{n}{at}", f, 0.8, 0.09, 1800) + 0.7 * thump(f"{n}t{at}", 70, 0.8, 0.05), 1500, .3), at, g)
    feed = filt(white(T, n + "feed"), 350, 1600, 1) * env(T, [(0, 0), (.3, 0), (.7, .1), (1.5, .16), (2.0, .05), (3, 0), (T, 0)])
    x += feed * (1 + 0.3 * slow(T, n + "f", 2, 14))
    at = 0.85
    while at < 1.72:                                                                 # igniter
        put(x, filt(white(.05, f"{n}{at}") * decay(.05, .0002, .004), 700, 4500), at, r.uniform(.12, .28)); at += r.uniform(.055, .08)
    for i, at in enumerate((1.5, 1.62, 1.69, 1.86)):                                # four engines light
        e = engine(T, n, i, 0.25)
        x += 0.17 * norm(hull(sweep(e, env(T, [(0, 90), (at, 90), (at + .15, 1100), (at + 1.0, 480), (T, 330)])), 1200)) * \
            env(T, [(0, 0), (at, 0), (at + .05, 1.5), (at + .5, .75), (at + 1.2, 1), (5.2, .8), (T, 0)])
        put(x, thump(f"{n}l{i}", 52 * TUNE[i], 1.2, 0.16, .5, .8), at, r.uniform(.45, .75))
    put(x, rattle(n, 1.2, 420, 30, .3), 1.9, .12)
    return soft(x * 0.6, 1.2)


@sound("dray/engine_stop", peak=-3)
def _(n):
    T = 8.0
    x, r = np.zeros(int(T * SR)), rng(n)
    for i, off in enumerate((.32, .4, .37, .52)):                                  # each burns out in its own time
        e = norm(hull(sweep(engine(T, n, i, 0.2), env(T, [(0, 420), (off, 380), (off + .6, 110), (T, 60)])), 900))
        gate = env(T, [(0, 1), (off, 1), (off + .12, .45), (off + .3, .55), (off + .8, .13), (off + 1.6, 0), (T, 0)])
        x += 0.16 * e * gate * (1 + 0.5 * env(T, [(0, 0), (off, 1), (T, 1)]) * slow(T, f"{n}s{i}", 5, 22))
    for at, f, g in ((0.3, 180, .5), (0.55, 230, .4), (1.15, 150, .3)):
        put(x, hull(strike(f"{n}{at}", f, 0.9, 0.1, 1600) + thump(f"{n}t{at}", 62, .9, .07), 1400, .3), at, g)
    x += filt(white(T, n + "v"), 500, 2600, 1) * env(T, [(0, 0), (.5, 0), (.7, .11), (1.6, .05), (3.2, .008), (4.5, 0), (T, 0)]) * (1 + .25 * slow(T, n + "vv", 3, 20))
    at, gap = 1.7, 0.13
    while at < 7.6:                                                                  # nozzles cooling
        f = r.choice([1150, 1420, 1730, 2250]) * r.uniform(.93, 1.07)
        put(x, strike(f"{n}k{at}", f, .25, .035, 4000, .5, 6), at, .11 * r.uniform(.25, 1) * np.exp(-at / 9))
        at += gap * r.uniform(.4, 1.9); gap *= 1.085
    return x


@sound("ship/burn_start", peak=-2)
def _(n):
    T = 5.5
    x = 0
    for i in range(4):
        e = sweep(engine(T, n, i, 0.9), env(T, [(0, 70), (.35, 100), (1.3 + i * .08, 900), (2.6, 650), (T, 420)]))
        x = x + norm(hull(e, 1300)) * env(T, [(0, 0), (.12 + i * .05, .25), (1.3, 1), (2.4, .85), (4, .5), (T, 0)])
    x = 0.17 * x
    sub = filt(white(T, n + "s"), 34, 75) + .6 * filt(white(T, n + "s2"), 80, 170)
    x += .5 * norm(sub) * env(T, [(0, 0), (.25, .5), (.9, 1), (2.2, .4), (4.5, 0), (T, 0)]) * .5
    put(x, thump(n, 41, 2, .4, .4, .7), .1, .8)
    put(x, thump(n + "2", 66, 1.2, .2, .3, .6), .17, .4)
    put(x, rattle(n, 2.2, 380, 22, .8, 26), .35, .1)
    put(x, creak(n, 1.8, 17, 30, 150), .8, .22)
    return soft(x * .7, 1.4)


# --- thrusters and mechanisms ------------------------------------------------------------------------

@sound("ship/rcs.1-4", peak=-3)
def _(n, i):
    dur, f0, bright = [(.16, 63, 900), (.26, 54, 700), (.12, 74, 1200), (.34, 59, 800)][i - 1]
    T = dur + .75
    gas = filt(white(T, n), 90, 1800, 1) * env(T, [(0, 0), (.012, 0), (.022, 1), (dur, .7), (dur + .03, .25), (dur + .16, 0), (T, 0)])
    x = .8 * norm(hull(gas * (1 + .3 * slow(T, n, 15, 70)), bright)) * .3
    put(x, thump(n, f0, .7, .07 + .02 * i), .012, .9)
    put(x, strike(n + "v", 330 + 60 * i, .3, .03, 2200), 0, .16)
    put(x, strike(n + "c", 290 + 45 * i, .3, .04, 1500), dur + .01 * i, .2)
    return x


@loop("ship/rcs_loop", gain=-3)
def _(n):
    T = 8
    gas = flow(T, n, [(85, 0), (160, 0), (320, -2), (650, -5), (1300, -9), (2600, -16)], .2, 6)
    return hull(gas * np.exp(.22 * slow(T, n + "f", 9, 45)), 1500, .4)


def drive(T, n, shaft, mesh, amps, grit, load=.25, cut=2200):
    """Motor or pump under load: shaft hum, gear-mesh noise that turns with it, oil flow, loose bits."""
    hum = norm(buzz(T, shaft, n, amps, 2.6))
    turn = chug(T, shaft / 9, n + "turn", .9, .7)
    teeth = norm(ring(noise(T, n + "m", -1), [mesh, mesh * 1.47, mesh * 2.18, mesh * 3.3], 9, [1, .7, .5, .3]))
    oil = norm(flow(T, n + "o", [(190, 0), (420, -2), (900, -5), (2100, -11)], .3, 4))
    loose = norm(ring(scatter(T, n + "r", grit, .9, .8), [mesh * 1.3, mesh * 2.9, mesh * 4.4], 14))
    x = .8 * hum * np.exp(load * slow(T, n + "ld", .2, 5)) + .55 * teeth * turn + .55 * oil + .22 * loose
    return hull(x, cut, .4)


@loop("ship/gear_loop", gain=-3)
def _(n): return drive(10, n, 87, 310, [1, .8, .55, .5, .3, .22, .15, .1], 45)


@loop("ship/panels_loop", rms=-22, gain=-3)
def _(n): return drive(8, n, 151, 640, [.7, .8, .35, .3, .2, .1], 90, .2, 2800)


@loop("ship/flap_loop", rms=-22)
def _(n):
    x = norm(drive(8, n, 118, 430, [1, .5, .5, .2, .15], 25, .4, 1800))
    return x + .35 * norm(hull(chug(8, 31, n + "g", 1.2, 2.5) * noise(8, n + "gn", -4), 500))   # air load groan


def latch(n, T, parts, cut, shake=.12, hiss=0):
    """parts: (time, body Hz, metal Hz, gain) hits, then loose fittings and a little pressure release."""
    x = np.zeros(int(T * SR))
    for k, (at, body, metal, g) in enumerate(parts):
        put(x, thump(f"{n}b{k}", body, 1, .09), at, g)
        put(x, strike(f"{n}m{k}", metal, 1, .13, 1900), at + .002, g * .6)
    put(x, rattle(n, .7, parts[-1][2] * 2.3, 34, .14), parts[-1][0] + .02, shake)
    if hiss:
        at = parts[-1][0]
        x += hiss * filt(white(T, n + "h"), 500, 3000, 1) * env(T, [(0, 0), (at + .05, 0), (at + .09, 1), (at + .3, .3), (at + .6, 0), (T, 0)])
    return .55 * x + .45 * hull(x, cut, .8) * x.std() / hull(x, cut, .8).std()


@sound("ship/gear_lock", peak=-3, gain=-4)
def _(n): return latch(n, 1.6, [(0, 88, 260, .3), (.13, 54, 145, 1), (.21, 74, 190, .4)], 1500, .14, .09)


@sound("ship/gear_up_lock", peak=-3, gain=-4)
def _(n): return latch(n, 1.5, [(0, 63, 175, .75), (.075, 96, 310, .45), (.31, 82, 235, .55)], 1300, .1)


@sound("ship/panels_lock", peak=-4, gain=-4)
def _(n): return latch(n, 1.0, [(0, 125, 390, .5), (.06, 98, 330, .8), (.11, 140, 520, .3)], 2400, .15)


# --- rooms of a live ship ------------------------------------------------------------------------------

@loop("ship/reactor", rms=-28, radius=4)
def _(n):
    T = 16
    hum = buzz(T, 52, n, [.5, 1, .5, .55, .22, .2, .1], 1.6) + .8 * buzz(T, 52.6, n + "2", [.4, .8, .5, .4, .2], 1.6)
    coolant = flow(T, n, [(75, 0), (140, 0), (260, -3), (520, -8), (1100, -14), (2400, -22)], .3, 1.5)
    gurgle = ring(scatter(T, n + "g", 60, .8, .9), [240, 330, 470, 610], 7)
    return hull(.65 * norm(hum) + .8 * norm(coolant) + .22 * norm(gurgle), 1500, .4)


@loop("ship/cabin_air", rms=-28)
def _(n):
    T = 20
    def side(s):
        x = flow(T, n + s, [(90, -4), (180, -1), (360, -2), (750, -5), (1500, -10), (3000, -16), (6000, -24)], .12, .8)
        return norm(x) + .3 * norm(ring(noise(T, n + s + "d", -3), [167, 312, 498, 905], 6, [1, .8, .5, .3]))
    a, b, c = side("a"), side("b"), side("c")
    return np.stack([a + .6 * c, b + .6 * c], 1)


@loop("ship/cooler", rms=-28, radius=2)
def _(n):
    T = 12
    pump = norm(ring(chug(T, 23.5, n, .5, 2) * noise(T, n + "p", -3), [71, 118, 236, 385], 6, [1, 1, .6, .4]))
    hum = norm(buzz(T, 94, n, [1, .6, .3, .25, .1], .9))
    fluid = norm(ring(scatter(T, n + "f", 130, .8, 1.0), [410, 560, 730, 980], 8, [.6, 1, .8, .4]))
    return filt(pump + .4 * hum + .25 * fluid + .5 * norm(flow(T, n, [(200, 0), (500, -4), (1200, -9), (3000, -17)], .2, 2)), 40, 3000)


def creak(n, T, r0, r1, f0, bright=1100):
    """Stick-slip: metal letting go in small jumps, faster and slower with the load, ringing a frame."""
    r = rng("cr" + n)
    load = np.sin(np.pi * t(T) / T) ** .7 * (.75 + .25 * slow(T, n, .5, 5))
    rate = (r0 + (r1 - r0) * np.interp(t(T), np.linspace(0, T, 6), r.uniform(0, 1, 6))) * np.exp(.25 * slow(T, n + "j", 4, 40))
    ph = np.cumsum(rate) / SR
    slip = np.flatnonzero(np.diff(np.floor(ph)) > 0)
    x = np.zeros(len(load))
    x[slip] = load[slip] ** 2 * np.exp(.55 * r.standard_normal(len(slip)))
    pad = np.concatenate([x, np.zeros(SR // 2)])
    f = f0 * np.array([1, 1.58, 2.31, 3.4, 4.7, 6.3]) * r.uniform(.94, 1.06, 6)
    y = filt(ring(pad, f, 13, [1, .9, .8, .5, .35, .2]), 50, bright)
    rub = filt(white(len(pad) / SR, n) * np.concatenate([load ** 3, np.zeros(SR // 2)]), 200, 900)
    return y / np.abs(y).max() + .05 * rub / rub.std() * .5


@sound("ship/creak.1-6", peak=-4)
def _(n, i):
    T, r0, r1, f0, bright = [(1.3, 24, 70, 170, 1300), (2.4, 9, 30, 118, 800), (.7, 45, 140, 260, 1700),
                             (3.2, 6, 55, 95, 700), (1.7, 60, 105, 205, 1100), (1.1, 5, 14, 140, 1200)][i - 1]
    x = creak(n, T, r0, r1, f0, bright)
    if i in (2, 4, 6): put(x, thump(n, 58 + 7 * i, .6, .08), T * [.62, .8, .45][i // 2 - 1], .5)
    return .5 * x + .5 * hull(x, bright, .7)


@sound("ship/touchdown.1-3", peak=-2.5, radius=4)
def _(n, i):
    T, hits = [(1.8, [(0, 62, .7), (.09, 71, .4)]), (2.2, [(0, 55, .8), (.05, 60, .6), (.46, 68, .7)]),
               (2.4, [(0, 43, 1.1), (.03, 52, .8), (.27, 58, .45)])][i - 1]
    x = np.zeros(int(T * SR))
    for k, (at, f, g) in enumerate(hits):
        put(x, thump(f"{n}{k}", f, 1.5, .12 + .03 * i, .4, .7), at, g)
        put(x, filt(white(.4, f"{n}s{k}") * decay(.4, .006, .05), 250, 1400), at, .35 * g)             # tyre scuff
        put(x, strike(f"{n}m{k}", 110 + 17 * k + 9 * i, 1, .12, 900), at + .012, .3 * g)
        put(x, rattle(f"{n}r{k}", 1.2, 330 + 50 * i, 26, .25, 12), at + .04, .13 * g)
    strut = hits[-1][0] + .06
    x += .1 * filt(white(T, n + "o"), 300, 1700, 1) * env(T, [(0, 0), (strut, 0), (strut + .08, 1), (strut + .35, .35), (strut + .8, 0), (T, 0)])
    put(x, creak(n, .7, 14, 40, 150), strut + .1, .16)
    return soft(.55 * x + .45 * hull(x, 1200, .7), 1.1)


@sound("ship/clank.1-4", peak=-3, radius=4)
def _(n, i):
    body, metal, damp, hits = [(95, 230, .14, [(0, 1)]), (70, 155, .2, [(0, 1), (.09, .35)]),
                               (130, 410, .08, [(0, .7), (.05, 1), (.17, .25)]), (82, 290, .17, [(0, 1), (.21, .5), (.3, .2)])][i - 1]
    x = np.zeros(int(1.2 * SR))
    for k, (at, g) in enumerate(hits):
        put(x, strike(f"{n}{k}", metal * (1 + .03 * k), 1, damp, 2300 - 300 * i, .4), at, .7 * g)
        put(x, thump(f"{n}t{k}", body, 1, .06), at, .7 * g)
    return .6 * x + .4 * hull(x, 1600, .7)


# --- air ---------------------------------------------------------------------------------------------------

def wide(fn, mid=.75):
    """Stereo from three independent takes: shared middle and separate edges."""
    a, b, c = (norm(fn(s)) for s in "abc")
    return np.stack([a * (1 - mid) ** .5 + c * mid ** .5, b * (1 - mid) ** .5 + c * mid ** .5], 1)


@loop("air/roar", "Outside", gain=-4)
def _(n):
    T = 16
    bands = [(50, -5), (95, -1), (180, 0), (350, -2), (700, -5), (1400, -9), (2800, -14), (5600, -21)]
    gust = np.exp(.16 * slow(T, n + "gust", 0, .5))[:, None]
    return wide(lambda s: flow(T, n + s, bands, .33, .7) * np.exp(.1 * slow(T, n + s, 5, 25))) * gust


@loop("air/entry", "Outside", gain=-3)
def _(n):
    T = 16
    def one(s):
        low = norm(flow(T, n + s, [(42, 0), (75, 1), (140, 0), (270, -4), (600, -10), (1400, -18)], .3, 2))
        low = steepen(low, .0005) * np.exp(.2 * slow(T, n + s + "f", 6, 30))
        rip = np.exp(1.3 * slow(T, n + s + "rip", 4, 45) + .4 * slow(T, n + s + "r2", 0, 1))
        tear = norm(steepen(filt(noise(T, n + s + "t", -2), 260, 1900), .0001) * rip)
        return low + .55 * tear
    return soft(wide(one, .8) * .2, 1.2)


@loop("air/buffet", "Outside", gain=-3)
def _(n):
    T = 14
    def one(s):
        air = norm(flow(T, n + s, [(60, 0), (120, 0), (250, -4), (600, -10), (1500, -17)], .5, 5))
        return air
    hits = scatter(T, n, 9, .5, .5, .055)
    soft_hits = filt(np.abs(hits), None, 45, 1)
    body = norm(ring(soft_hits, [47, 68, 104, 163], 3.2, [1, 1, .8, .5]))
    grit = np.sqrt(np.maximum(filt(np.abs(hits), None, 7, 1), 0)); grit /= grit.mean()
    shake = norm(ring(scatter(T, n + "r", 70, .8) * grit, [310, 520, 840, 1250], 11, [1, .8, .6, .3]))
    x = .6 * wide(one, .6) * (.55 + .45 * grit)[:, None] + (body + .16 * shake)[:, None]
    return soft(x * .28, 1.6)


@loop("air/whistle", "Outside", rms=-27, gain=-2)
def _(n):
    T = 12
    def one(s):
        x = .8 * norm(filt(noise(T, n + s), 1500, 5000, 1) * np.exp(.35 * slow(T, n + s + "a", 0, 3)))
        for k, (f, g) in enumerate([(1240, 1), (1710, .7), (2380, .35)]):               # edges singing: noise-wide lines that wander
            w = f"{n}{s}{k}"
            ph = 2 * np.pi * round(f * T) * t(T) / T + 350 * slow(T, n + f"dr{k}", 0, .35) + 3 * slow(T, w + "p", 2, 40)
            c = slow(T, w + "i", 0, 45) * np.cos(ph) + slow(T, w + "q", 0, 45) * np.sin(ph)
            x = x + g * .7 * c * np.exp(.6 * slow(T, n + f"am{k}", 0, 1.2))
        return x
    return wide(one, .7)


@loop("ship/dust_hiss", "Outside", rms=-24, gain=-3)
def _(n):
    T = 10
    def one(s):
        sand = filt(scatter(T, n + s, 2600, 1.0, .5), 500, 1300)
        pings = ring(scatter(T, n + s + "p", 60, .7, .7), [520, 870, 1310, 1980], 12, [.7, 1, .8, .4])
        wash = flow(T, n + s, [(500, -2), (1200, 0), (2600, -6)], .35, 2)
        return norm(sand) + .3 * norm(pings) + .7 * norm(wash)
    return wide(one, .5)


# --- cockpit warnings ----------------------------------------------------------------------------------------

def alarm(T, notes, reed=.3):
    """notes: (start, length, Hz, level). A rounded tone in a small panel speaker."""
    x = np.zeros(int(T * SR))
    for at, ln, f, g in notes:
        tt = t(ln + .12)
        ph = 2 * np.pi * f * tt
        tone = sum(np.sin(k * ph + .4 * k) * reed ** (k - 1) for k in range(1, 7)) + .35 * np.sin(1.004 * ph)
        put(x, tone * np.minimum(1, tt / .008) * np.where(tt < ln, 1 - .25 * tt / ln, .75 * np.exp(-(tt - ln) / .022)), at, g)
    return filt(ring(x, [780, 1650], 3, [.25, .2], 1.0), 220, 3200)


def warning(name, *a, **k):
    sound("alarm/" + name, "UI", peak=-6, gain=-3 if name in ["caution", "fuel"] else 0, caption="alarm." + name)(lambda n: alarm(*a, **k))


warning("caution", .75, [(0, .09, 620, .8), (.16, .3, 620, 1)])                                    # short, long
warning("stall", 1.6, [(i * .125, .062, 392, 1) for i in range(12)], reed=.55)                     # fast reedy stutter
warning("heat", 2.6, [(i * .85, .55, f, g) for i, g in enumerate((.8, .9, 1)) for f in (466, 494)], reed=.25)   # slow, beating
warning("gear", 1.9, [(0, .8, 311, 1), (.95, .13, 311, .9), (1.2, .13, 311, .9)], reed=.5)         # long horn, two shorts
warning("fuel", 1.7, [(0, .16, 554, 1), (.32, .16, 494, .95), (.8, .4, 415, .9)], reed=.2)         # three falling


def save_loop(bank, sid, x, kw):
    """Vorbis adds its own error at each end, which ticks on dark sounds. A loop can start anywhere,
    so try start points until the decoded file joins as smoothly as the rest of it."""
    best = (9e9, 0)
    for k in [*range(80), None]:
        at = best[1] if k is None else int(len(x) * k * 0.618034) % len(x)
        bank.items.pop(sid, None)
        bank.save(sid, np.roll(x, -at, 0), quality=7, **kw)
        jump = seam_jump(decode(OUT / f"{sid}.ogg"))
        best = min(best, (jump, at))
        if jump < 0.8: break


def make(i):
    sid, fn, take, _ = MAKERS[i]
    return fn(sid, *take)


if __name__ == "__main__":
    bank, want = Bank("ship"), tuple(sys.argv[1:])
    todo = [i for i, (sid, *_) in enumerate(MAKERS) if not want or sid.startswith(want)]
    if want:
        bank.items = {k: v for k, v in json.loads((OUT / "ship.json").read_text()).items() if not k.startswith(want)}
    with Pool() as pool, ThreadPool() as savers:
        waits = []
        for i, x in zip(todo, pool.imap(make, todo)):
            sid, _, _, kw = MAKERS[i]
            if kw.get("loop"): waits.append(savers.apply_async(save_loop, (bank, sid, x, kw)))
            else: bank.save(sid, x, **kw)
        for w in waits: w.get()
    bank.close()
