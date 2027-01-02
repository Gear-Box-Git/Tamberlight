"""Bank `more`: knocks through the hull, water, falls and helmets, tools, weather, caves, the Wick, small room machines,
the ground rover.

Run: python art/audio/gen_more.py             whole bank and more.json
     python art/audio/gen_more.py wick knock  only those groups, other sounds left as they are
"""
import json, sys
from multiprocessing import Pool
import numpy as np
from check_bank import decode, seam_jump
from tl_audio import OUT, SR, Bank, band, db, env, noise, reverb, rng, soft, t
import gen_engines as E
import gen_ship as S
import gen_world as W
from gen_world import air, burst, contact, grit, metal, mix, motor, norm, rattle, room, rustle, slam, slow, snap, solenoid, takes, thud

B = W.B = Bank("more")


def loop(sid, x, rms=-20, bus="World", radius=0.0, gain=0.0, q=5):
    """The codec is least exact at the ends, so start where the decoded file joins most smoothly."""
    x, best = band(x, 28), (9e9, 0)
    for k in [*range(24), None]:
        at = best[1] if k is None else int(len(x) * k * 0.618034) % len(x)
        B.items.pop(sid, None)
        B.save(sid, np.roll(x, -at, 0), bus=bus, loop=True, rms=rms, peak=-2, radius=radius, gain=gain, quality=q)
        jump = seam_jump(decode(OUT / f"{sid}.ogg"))
        best = min(best, (jump, at))
        if jump < 0.8:
            break


def unit(x):
    return x / x.std()


# ---------------------------------------------------------------- something meets the hull


def knock():
    xs = []
    for i, (body, plate, damp) in enumerate(((78, 176, .05), (92, 214, .04), (70, 149, .06), (84, 238, .045)), 1):
        n, x = f"knock{i}", np.zeros(int(0.9 * SR))
        S.put(x, S.thump(n, body, 0.8, 0.05, 0.3, 0.6), 0, 0.8)
        S.put(x, S.strike(n, plate, 0.7, damp, 1300, 0.7), 0.001, 0.6)
        S.put(x, S.strike(n + "b", plate * 1.12, 0.5, damp, 1000, 0.5), 0.035 + 0.012 * i, 0.22)
        S.put(x, S.rattle(n, 0.4, 520, 40, 0.06, 4), 0.05, 0.06)
        xs.append(0.5 * x + 0.5 * S.hull(x, 1300, 0.7, 3))
    takes("knock/hull", xs, "Ship", -5, 1.3, 6)
    xs = []
    for i in (1, 2):
        n, x = f"hard{i}", np.zeros(int(2.0 * SR))
        S.put(x, S.thump(n, 50 + 6 * i, 1.4, 0.13, 0.5, 0.9), 0, 1)
        S.put(x, S.strike(n, 118 + 21 * i, 1.0, 0.09, 1700, 0.9), 0.001, 0.6)
        S.put(x, S.thump(n + "b", 70, 0.8, 0.07, 0.3, 0.7), 0.085 + 0.03 * i, 0.4)
        S.put(x, grit(n, [(0, 1), (0.08, 0.6), (0.35, 0)], 240, 350, 2600, 0.004), 0, 0.22)       # plate giving way
        S.put(x, S.rattle(n, 1.0, 430, 26, 0.2, 14), 0.06, 0.15)
        S.put(x, S.creak(n, 0.8, 18, 60, 170), 0.3, 0.10)
        xs.append(0.5 * x + 0.5 * S.hull(x, 1500, 0.7, 3))
    takes("knock/hard", xs, "Ship", -2, 1.8, 10)
    T, n = 14, "scrape"
    load = np.exp(0.5 * slow(T, n, 1.1) + 0.3 * slow(T, n + "f", 9))
    slips = band(S.scatter(T, n, 85, 0.9, 1.1, 0.002) + 0.5 * S.scatter(T, n + "s", 300, 0.7, 1.3), None, 700)
    ringing = unit(S.ring(slips, [132, 187, 268, 391, 560, 815, 1190, 1730], 7, [1, .9, .9, .7, .5, .35, .2, .1]))
    rub = unit(band(noise(T, n + "r", -3), 180, 2400)) * np.exp(0.45 * S.slow(T, n + "r", 6, 60))
    x = (0.8 * ringing + 0.6 * rub) * load + 0.3 * unit(band(noise(T, n + "l", -4), 45, 160)) * load
    loop("knock/scrape", soft(unit(S.hull(x, 1800, 0.45, 3)) * 0.3, 1.5), -21, "Ship", 8)


# ---------------------------------------------------------------- water


def bubbles(n, points, rate, lo, hi, size=1.0):
    """Air shut in by water: each bubble is a short note, higher when smaller, rising a little as it nears the top."""
    secs, r = points[-1][0], rng("bubble" + n)
    y = np.zeros(int((secs + 0.3) * SR))
    dens = np.maximum(env(secs, points), 0)
    for at in r.choice(len(dens), int(rate * dens.mean() * secs) + 1, p=dens / dens.sum()):
        f = lo * (hi / lo) ** r.beta(1.6, 1.6)
        tau = size * r.uniform(3, 7) / f
        tt = t(min(tau * 7, 0.25))
        b = np.sin(2 * np.pi * f * (tt + 0.5 * r.uniform(0, 0.12) / tau * tt ** 2)) * np.exp(-tt / tau) * np.minimum(1, tt * f / 2)
        S.put(y, b, at / SR, r.lognormal(0, 0.6) * (lo / f) ** 0.4)
    return norm(y)


def splash(n, secs, lo, hi, att):
    """Thrown water: a sheet of noise that breaks into drops."""
    e = [(0, 0), (att, 1), (secs * 0.4, 0.3), (secs, 0)]
    sheet = band(noise(secs, n, -3), lo, hi) * env(secs, e) ** 1.5 * (1 + 0.4 * slow(secs, n, 40))
    return mix((norm(sheet), 0, 0.8), (grit(n, [(0, 0), (att, 0.6), (secs * 0.45, 1), (secs, 0)], 500, 900, 6500, 0.0012), 0, 0.35))


def water():
    r = rng("waterstep")
    def step(kind, i):
        n, run = f"w{kind}{i}", kind == "run"
        d, gap = (0.32, 0.05) if run else (0.42, r.uniform(0.10, 0.15))
        return mix((thud(n, 92 * r.uniform(0.9, 1.1), 0.03, 0.7), 0, 0.6), (splash(n, d * r.uniform(0.85, 1.15), 260, 5200 if run else 3600, 0.018 if run else 0.035), 0, 0.8 if run else 0.55),
                   (bubbles(n, [(0, 0.2), (0.05, 1), (d, 0)], 90, 330, 1900), 0.03, 0.22), (splash(n + "t", 0.28, 400, 4200, 0.05), gap, 0.35),
                   (contact(n, "stone", False, 0.6), 0, 0.10))
    takes("step/water_walk", [step("walk", i) for i in range(1, 7)], "Foot", -5, 1.4, 2.0, -5)
    takes("step/water_run", [step("run", i) for i in range(1, 7)], "Foot", -4, 1.6, 3.0, -2)
    takes("step/water_land", [mix((thud(f"wl{i}", 62, 0.06, 0.8), 0, 1), (splash(f"wl{i}", 0.75, 200, 5000, 0.03), 0, 0.9), (splash(f"wlb{i}", 0.5, 500, 5500, 0.08), 0.12, 0.3),
                                  (bubbles(f"wl{i}", [(0, 0), (0.08, 1), (0.6, 0)], 110, 220, 1500), 0.04, 0.3)) for i in (1, 2, 3)], "Foot", -3, 1.7, 4.0)
    # an arm drawn through water: a slow push, then drips off the glove
    takes("swim/stroke", [mix((norm(band(noise(d, f"sk{i}", -5), 110, 1300) * np.sin(np.pi * t(d) / d) ** 1.6 * (1 + 0.45 * slow(d, f"sk{i}", 12))), 0, 0.9), (splash(f"sk{i}", 0.4, 350, 3200, 0.07), 0.05, 0.22),
                              (bubbles(f"sk{i}", [(0, 0), (d * 0.5, 1), (d, 0)], 45, 280, 1300), 0.05, 0.2), (bubbles(f"skd{i}", [(0, 1), (0.4, 0)], 30, 700, 2200), d * 0.55, 0.05)) for i, d in enumerate((0.9, 1.1, 0.8, 1.0), 1)], "Foot", -7, 1.3, 2.5, -4)
    takes("swim/splash", [mix((thud(f"sp{i}", 55, 0.09, 0.9), 0, 0.9), (splash(f"sp{i}", 1.3, 180, 5200, 0.05), 0, 1), (splash(f"spb{i}", 0.8, 500, 5200, 0.16), 0.22, 0.35),
                              (bubbles(f"sp{i}", [(0, 0), (0.15, 1), (1.3, 0)], 120, 170, 1200, 1.3), 0.08, 0.4)) for i in (1, 2, 3)], "Foot", -3, 1.6, 5)
    s = 26
    deep = W.st(s, "un", -6, 40, 380) * W.lvl(s, "un", 0.4, 2.2)
    past = W.st(s, "unp", -5, 180, 900, 1) * W.lvl(s, "unp", 0.7, 3.5)
    r, p = rng("under"), []
    for k in range(20):
        a, b = r.uniform(0, s), bubbles(f"un{k}", [(0, 0), (0.1, 1), (r.uniform(0.3, 0.9), 0)], 26, 150, 620, 1.6)
        w = r.uniform(0.15, 0.85) * np.pi / 2
        p.append((np.stack([b * np.cos(w), b * np.sin(w)], 1), a, r.uniform(0.2, 1)))
    loop("swim/under", band(deep + 0.35 * past + 0.5 * mix(*p, loop=s), 45, 900), -26, "Foot", gain=-2, q=8)


# ---------------------------------------------------------------- mining


def mining():
    r, xs = rng("seam"), []
    for i in (1, 2, 3):
        bits = [(burst(f"se{i}{k}", 0.05, 600, 3200, 0.005, -4), 0.12 + r.uniform(0, 0.9) ** 1.6, r.uniform(0.04, 0.16)) for k in range(16)]
        xs.append(mix((burst(f"se{i}", 0.12, 300, 2600, 0.012, -3), 0, 0.9), (burst(f"sel{i}", 0.4, 90, 700, 0.07, -5), 0.004, 0.8), (thud(f"se{i}", 78, 0.07, 0.9), 0.01, 0.8), *bits))
    takes("seam/crack", xs, "World", -3, 1.4, 6)


# ---------------------------------------------------------------- body and suit


def body():
    takes("foot/helmet_on", [mix((rustle("hon", 0.5, 2), 0, 0.2), (burst("hon", 0.03, 200, 1800, 0.006, -4), 0.30, 0.5), (thud("hon", 125, 0.03, 0.7), 0.31, 0.7),
                                 (snap("hon1", 820, 180), 0.62, 0.7), (slam("hon1", 125, 0.02, 330, 0.03), 0.622, 0.55), (snap("hon2", 900, 190), 0.80, 0.6), (slam("hon2", 118, 0.02, 300, 0.03), 0.802, 0.5),
                                 (air("hon", [(0, 0), (0.06, 1), (0.3, 0.45), (0.9, 0)], 350, 2600, 0.2, -4), 0.92, 0.22))], "Foot", -6, 1.4, 2, -3)
    takes("foot/helmet_off", [mix((snap("hof1", 860, 180), 0, 0.7), (slam("hof1", 125, 0.02, 320, 0.03), 0.002, 0.5), (air("hof", [(0, 0), (0.02, 1), (0.12, 0.4), (0.4, 0)], 400, 3800, 0.25, -3), 0.05, 0.35),
                                  (snap("hof2", 780, 170), 0.24, 0.5), (burst("hof", 0.045, 220, 2200, 0.02, -4), 0.42, 0.4), (rustle("hof", 0.55, 2), 0.38, 0.22))], "Foot", -6, 1.4, 2, -3)
    r = rng("fall")
    takes("foot/fall", [mix((thud(f"fa{i}", 72, 0.05, 1.0), 0, 0.8), (burst(f"fa{i}", 0.03, 150, 1500, 0.004, -4), 0, 0.6), (thud(f"fab{i}", 70, 0.055, 0.9), r.uniform(0.09, 0.15), 1),
                            (burst(f"fab{i}", 0.04, 130, 1300, 0.005, -4), 0.12, 0.5), (thud(f"fac{i}", 95, 0.03, 0.8), r.uniform(0.24, 0.34), 0.4),
                            (rustle(f"fa{i}", 0.6, 3), 0.02, 0.28), (rattle(f"fa{i}", 5, 0.35, 700, 3200, 0.014), 0.1, 0.08)) for i in (1, 2, 3)], "Foot", -3, 1.8, 4)


# ---------------------------------------------------------------- the hand tool


def buzz_motor(n, T, shaft, mesh, load, grain, cut):
    """Small motor working against something: speed and tone sag together as the load comes and goes."""
    drag = slow(T, n + "drag", 2.5)
    f = shaft * (1 - 0.035 * load * np.clip(drag, -2, 2) + 0.006 * slow(T, n + "w", 14))
    ph = np.cumsum(f) / SR
    ph *= round(ph[-1]) / ph[-1]
    r = rng(n)
    hum = unit(sum(a * np.sin(2 * np.pi * (k * ph + r.random())) * np.exp(0.3 * slow(T, f"{n}h{k}", 8)) for k, a in enumerate((1, .7, .55, .3, .25, .15, .1), 1)))
    turn = 0.5 + (0.5 + 0.5 * np.cos(2 * np.pi * ph)) ** 2
    teeth = unit(S.ring(noise(T, n + "t", -2), [mesh, mesh * 1.43, mesh * 2.2], 6, [1, .7, .35])) * turn
    flow = unit(band(noise(T, n + "a", -3), 250, 2600))
    return band(0.55 * hum + 0.55 * teeth * np.exp(0.3 * load * drag) + 0.2 * flow + grain * np.exp(0.6 * load * drag), 70, cut), drag


def suit():
    """Cold gas from a nozzle on the back: a valve, a short soft rush, and the valve again, heard through the suit."""
    xs = [mix((snap(f"sj{i}", 620, 140), 0, 0.25), (air(f"sj{i}", [(0, 0), (0.02, 1), (s, 0.8), (s + 0.1, 0)], 220, 2200, 0.2, -4), 0.01, 0.7), (snap(f"sje{i}", 540, 130), s, 0.15))
          for i, s in enumerate((0.22, 0.28, 0.25), 1)]
    takes("suit/jet", xs, "Foot", -8, 1.3, 2, -4)


def tool():
    takes("tool/out", [mix((rustle("to", 0.32, 1), 0, 0.22), (snap("to1", 760, 170), 0.10, 0.45), (burst("to", 0.03, 300, 2600, 0.01, -4), 0.14, 0.3), (slam("to", 135, 0.018, 360, 0.025), 0.30, 0.6), (snap("to2", 1050, 210), 0.36, 0.5))], "Foot", -7, 1.3, 2, -4)
    takes("tool/away", [mix((snap("ta1", 960, 200), 0, 0.4), (burst("ta", 0.035, 280, 2200, 0.012, -4), 0.08, 0.35), (rustle("ta", 0.3, 1), 0.05, 0.22), (slam("ta", 110, 0.024, 290, 0.03), 0.25, 0.75), (snap("ta2", 720, 160), 0.33, 0.45))], "Foot", -7, 1.3, 2, -4)
    T = 9
    # beam: coils gripping a load. Core hum from loose plates, and a cooling fan
    coil = unit(S.buzz(T, 62, "beam", [1, .75, .6, .35, .3, .15, .12, .08], 1.2)) * np.exp(0.22 * slow(T, "beaml", 1.6))
    plates = unit(S.ring(S.chug(T, 124, "beamp", 0.5, 1.5) * noise(T, "beamp", -3), [310, 520, 870, 1350], 5, [1, .8, .45, .25]))
    loop("tool/beam", band(0.6 * coil + 0.45 * plates + 0.35 * unit(band(noise(T, "beamf", -4), 200, 1800)), 80, 2600), -23, radius=3, gain=-2)
    # patch: paste pushed through a nozzle by a small pump, crackling as it sets
    push = np.exp(0.35 * slow(T, "patchp", 3))
    paste = unit(S.ring(band(S.scatter(T, "patch", 260, 0.5, 0.8), None, 900), [420, 640, 930, 1400], 5, [1, .9, .6, .3])) * push
    x = 0.55 * paste + 0.55 * unit(band(noise(T, "patchn", -3), 350, 3000)) * push + 0.5 * unit(S.buzz(T, 74, "patchm", [1, .6, .4, .2, .1], 1.5)) + 0.6 * grit("patchs", [(0, 1), (T, 1)], 40, 900, 2800, 0.003, 0.5)
    loop("tool/patch", band(x, 90, 3200), -23, radius=3, gain=-2)
    # cutter: a small blade in plate. Grain is chips coming off
    chips = unit(S.ring(S.scatter(T, "cut", 420, 0.9, 1.0), [580, 910, 1450, 2150], 5, [1, 1, .6, .3]))
    x, drag = buzz_motor("cutter", T, 146, 720, 1.0, 0.55 * chips, 3600)
    loop("tool/cutter", soft(unit(x + 0.25 * unit(band(noise(T, "cutf", -2), 900, 4200)) * np.exp(0.5 * drag)) * 0.35, 1.3), -20, radius=6)
    # drill: slower and heavier, hammering through rock
    T = 10
    hits = unit(S.ring(band(np.maximum(S.scatter(T, "drill", 24, 0.5, 0.2, 0.026), 0) + 0.4 * S.scatter(T, "drillc", 150, 0.8, 0.8), None, 900, 1), [115, 190, 330, 560, 980, 1600], 4, [1, 1, .9, .7, .4, .25]))
    x, _ = buzz_motor("drill", T, 79, 410, 1.2, 1.0 * hits, 3000)
    loop("tool/drill", soft(unit(x + 0.3 * unit(band(noise(T, "drills", -3), 300, 2800)) * np.exp(0.4 * slow(T, "drills", 5))) * 0.35, 1.4), -20, radius=7)
    # scan: a little fan, and a mirror stepping round behind glass
    T, r = 8, rng("scan")
    steps = [(snap(f"sc{k % 9}", 1500 * r.uniform(0.95, 1.05), 260, 0.4), a + r.uniform(-0.006, 0.006), r.uniform(0.5, 1)) for k, a in enumerate(np.arange(0.02, T - 0.02, T / 61))]
    fan = unit(band(noise(T, "scanf", -3), 250, 2200)) + 0.35 * unit(S.buzz(T, 118, "scanb", [1, .5, .3, .15], 1.2))
    loop("tool/scan", band(0.6 * fan + 2.2 * mix(*steps, loop=T), 120, 4000), -27, radius=2, gain=-2)
    # med: a small pump, uneven strokes, warm air
    T, r, a, p = 12, rng("med"), 0.0, []
    while a < T - 0.55:
        d = r.uniform(0.30, 0.40)
        p.append((air(f"md{a:.2f}", [(0, 0), (d * 0.4, 1), (d, 0)], 200, r.uniform(1000, 1500), 0.15, -4), a, r.uniform(0.6, 1)))
        p.append((thud(f"md{a:.2f}", 130, 0.014, 0.8), a + d * 0.9, r.uniform(0.15, 0.3)))
        a += d + r.uniform(0.12, 0.30)
    loop("tool/med", 3 * mix(*p, loop=T) + 0.35 * unit(band(noise(T, "medf", -4), 180, 2200)) + 0.22 * unit(S.buzz(T, 96, "medh", [1, .4, .3, .1], 1)), -26, radius=2, gain=-2)


# ---------------------------------------------------------------- weather


def weather():
    s = 40
    loop("weather/wind", W.wind(s, "ww", 60, 3200, -5, 3.4, 0.11), -24, "Outside")
    xs = []
    for i, d in enumerate((4.2, 5.6, 3.4), 1):
        n = f"gust{i}"
        swell = env(d, [(0, 0), (d * 0.42, 1), (d * 0.6, 0.75), (d, 0)])
        top = 0.5 - 0.5 * np.cos(np.pi * swell)
        # the top of the spectrum opens last and shuts first
        x = [sum(unit(band(noise(d, f"{n}{c}{j}", -4), f * 0.66, f * 1.5)) * g * top ** (1 + 0.55 * j) * db(1.8 * slow(d, f"{n}{c}{j}", 3))
                 for j, (f, g) in enumerate(((95, 1), (190, .9), (380, .65), (800, .4), (1700, .2), (3400, .08)))) for c in "lr"]
        xs.append(np.stack([x[0], 0.45 * x[0] + 0.8 * x[1]], 1))
    for i, x in enumerate(xs, 1):
        B.save(f"weather/gust.{i}", band(x, 55), bus="Outside", rms=-23, peak=-5, quality=5)
    s = 40
    g = np.clip(slow(s, "wsg", 0.16) + 0.4 * slow(s, "wsq", 0.9), -2, 2)[:, None]
    storm = W.wind(s, "ws", 45, 4800, -4.5, 4.2, 0.16) + 0.5 * W.st(s, "wsr", -6, 45, 170) * db(3 * g)
    sand = W.st(s, "wss", -2, 1400, 7000, 1) * db(5 * g + 2 * slow(s, "wssf", 3)[:, None])
    loop("weather/storm", soft(unit(storm + 0.10 * unit(sand)) * 0.25, 1.3), -20, "Outside")
    s = 24
    r, sides = rng("gritpan"), []
    clumps = [(k * 0.5, float(v)) for k, v in enumerate(r.lognormal(0, 0.6, 48))]
    clumps.append((s, clumps[0][1]))
    for c in "lr":
        ticks = grit("wg" + c, clumps, 210, 700, 3600, 0.0011, 0.6)
        dull = grit("wgd" + c, clumps, 120, 280, 900, 0.004, 0.8)                                 # felt through the shell
        sides.append(unit(ticks) + 1.0 * unit(dull) + 0.35 * unit(band(noise(s, "wgn" + c, -3), 500, 3600)) * db(3 * slow(s, "wgn", 1.2)))
    x = np.stack(sides, 1)
    loop("weather/grit", band(np.stack([x[:, 0] + 0.3 * x[:, 1], x[:, 1] + 0.3 * x[:, 0]], 1), 200, 6000), -27, "Outside")


def thunder(n, secs, claps, lo, hi, dull):
    """A bolt is kilometres long, so its near end is heard first and the rest rolls in after it, each part duller than
    the one before. `dull` is how far the top has fallen by the end, as a share of hi."""
    r, p = rng(n), []
    for i in range(claps):
        k = i / max(claps - 1, 1)
        a = 0.0 if i == 0 else secs * 0.62 * (k ** 1.3) * r.uniform(0.8, 1.15)
        d = r.uniform(0.35, 0.9) * (1 + k)
        top = hi * (1 - (1 - dull) * k ** 0.6)
        x = band(noise(d * 4, f"{n}{i}", -4.5), lo, top, 2) * np.minimum(1, t(d * 4) / (0.02 + 0.14 * k + 0.12 * (1 - hi / 1100))) * np.exp(-t(d * 4) / d)
        x = x * np.exp(0.5 * slow(d * 4, f"{n}{i}", 9))
        p.append((norm(x), a, r.uniform(0.45, 1.0) * (1 - 0.55 * k)))
    x = mix(*p)[:int(secs * SR)]
    x = np.concatenate([x, np.zeros(max(0, int(secs * SR) - len(x)))])
    x = reverb(x, 3.2, n, top, 0.45)[:, 0][:int(secs * SR)]
    return x * env(len(x) / SR, [(0, 1), (secs * 0.55, 0.8), (secs * 0.97, 0), (len(x) / SR, 0)])


def storms():
    s = 42
    # Snow as dry as sand: a deep, even wind, and under it the hiss of it running over the crust, never as loud as Oru's.
    g = np.clip(slow(s, "sng", 0.14) + 0.4 * slow(s, "snq", 0.7), -2, 2)[:, None]
    blow = unit(W.wind(s, "sn", 52, 2600, -4.8, 3.6, 0.13)) + 0.35 * unit(W.st(s, "snr", -6, 50, 150)) * db(2.5 * g)
    snow = W.st(s, "sns", -3, 1100, 4800, 0.9) * db(4 * g + 2.5 * slow(s, "snsf", 2)[:, None])
    loop("weather/snow", soft(unit(blow + 0.13 * unit(snow)) * 0.25, 1.2), -21, "Outside")
    # Hale has hardly any air to roar. Filings tick on the helmet and the suit, heard through them: dull, uneven, close.
    s, r, sides = 26, rng("filings"), []
    clumps = [(k * 0.5, float(v)) for k, v in enumerate(r.lognormal(0, 0.8, 52))]
    clumps.append((s, clumps[0][1]))
    for c in "lr":
        shell = grit("fl" + c, clumps, 95, 340, 1500, 0.0035, 0.8)
        fine = grit("flf" + c, clumps, 160, 900, 3000, 0.0014, 0.6)
        sides.append(unit(shell) + 0.45 * unit(fine) + 0.30 * unit(band(noise(s, "fln" + c, -4), 120, 1200)) * db(3 * slow(s, "fln", 0.9)))
    x = np.stack(sides, 1)
    loop("weather/filings", band(np.stack([x[:, 0] + 0.35 * x[:, 1], x[:, 1] + 0.35 * x[:, 0]], 1), 110, 4200), -29, "Outside")
    # A spark from cloth to metal at arm's length: one dry tick with a smaller one or two after it. Not an arc, and no buzz.
    xs = []
    for i, more in enumerate((1, 2, 0, 1), 1):
        n, r = f"static{i}", rng(f"static{i}")
        tick = lambda k, g: mix((burst(f"{n}{k}", 0.0011, 700, 5200, 0.0002, -2), 0, 0.9 * g), (burst(f"{n}b{k}", 0.006, 240, 1300, 0.0006, -3), 0.0004, 0.6 * g))
        xs.append(mix((tick("a", 1), 0, 1), *[(tick(f"m{j}", r.uniform(0.3, 0.55)), r.uniform(0.018, 0.07) * (j + 1), 1) for j in range(more)]))
    takes("weather/static", xs, "World", -10, 1.2, 1.5, -6)
    takes("weather/thunder", [thunder(f"th{i}", d, k, 48, 1100, 0.25) for i, (d, k) in enumerate(((7.5, 8), (9.0, 10), (6.5, 7)), 1)], "Outside", -4, 1.5, 30)
    takes("weather/thunder_far", [thunder(f"tf{i}", d, k, 55, 330, 0.5) for i, (d, k) in enumerate(((9.5, 7), (11.0, 9), (8.5, 6)), 1)], "Outside", -7, 1.3, 30, -4)


def cave():
    s = 44
    # air moving in a far passage, and stone ticking a long way off
    draught = W.wind(s, "cv", 45, 1400, -6, 2.6, 0.07)
    hollow = sum(W.st(s, f"cvh{f}", 0, f * 0.9, f * 1.1, 0.8) * W.lvl(s, f"cvh{f}", 0.12, 3) * g for f, g in ((84, 1), (127, .7), (205, .4)))
    far = W.distant(s, "cvd", 12, lambda n, r: bubbles(n, [(0, 1), (0.02, 0)], 60, 600, 1500, 2) if r.random() < 0.6 else grit(n, [(0, 1), (0.3, 0.2), (0.9, 0)], 40, 500, 2500, 0.004), 3.8, 1600)
    loop("bed/cave", draught + 0.45 * hollow + 0.14 * far, -30, gain=0)
    xs = []
    for i, f in enumerate((640, 900, 520), 1):
        n = f"drip{i}"
        plop = mix(*[(bubbles(f"{n}{k}", [(0, 1), (0.012, 0)], 1, f * m, f * m * 1.1, 1.3), a, g) for k, (m, a, g) in enumerate(((1, 0, 1), (1.37, 0.021, 0.6), (0.74, 0.048, 0.45)))])
        x = mix((burst(n, 0.004, 900, 5000, 0.0005), 0, 0.5), (plop, 0.012, 0.9), (splash(n, 0.14, 700, 4500, 0.008), 0.008, 0.45), (bubbles(n + "s", [(0, 1), (0.12, 0)], 50, 1100, 3000), 0.03, 0.15))
        xs.append(room(x, 1.9, "cave", 0.34, 2600))
    takes("cave/drip", xs, peak=-9, drive=1.0, radius=4, gain=-4)


# ---------------------------------------------------------------- the Wick: light going out, and coming back


def narrow(T, n, f, width):
    """Noise a few Hz wide: a note with a slow life of its own."""
    spec = np.fft.rfft(rng(n).standard_normal(int(T * SR)))
    return np.fft.irfft(spec * np.exp(-0.5 * ((np.fft.rfftfreq(int(T * SR), 1 / SR) - f) / width) ** 2), int(T * SR))


def glass_note(T, n, f):
    """Rubbed glass: a thin note at the bar's own odd multiples that trembles and is never quite level."""
    y = 0
    for m, a, w in ((1, 1, 0.25), (2.32, .20, 0.4), (4.25, .04, 0.7)):
        hz = round(f * m * T) / T                                          # whole cycles, so it loops
        y = y + a * (np.sqrt(2) * np.sin(2 * np.pi * hz * t(T) + 0.5 * slow(T, f"{n}{m}", 1.5)) + 0.5 * unit(narrow(T, f"{n}{m}", hz, w))) * db(1.2 * slow(T, f"{n}l{m}", 0.4))
    return unit(y)


def strain():
    # the flame licks the glass outside its ring: a dull double knock inside the housing, with no ring to it
    xs = [mix((thud(f"st{i}", f, 0.05, 0.8), 0, 1), (thud(f"stb{i}", f * 1.35, 0.035, 0.6), 0.09, 0.5), (metal(f"st{i}", 520, 1900, 4, 0.02, 1.0), 0, 0.08)) for i, f in ((1, 92), (2, 104))]
    takes("wick/strain", [room(x, 0.3, f"strain{i}", 0.12, 1600) for i, x in enumerate(xs)], "Ship", -8, 0.5, 4)


def wick():
    T = 24
    # warming: the ship's hum with a heavy coil under it, moving very slowly
    coil = unit(S.buzz(T, 47, "warm", [.5, 1, .7, .55, .3, .22, .12, .08], 1.0)) * np.exp(0.25 * slow(T, "warm", 0.3))
    heat = unit(S.flow(T, "warmf", [(110, 0), (220, 0), (440, -4), (900, -10), (1800, -18)], .3, 1.2))
    tick = unit(S.ring(band(S.scatter(T, "warmt", 2.2, 0.8), None, 700), [640, 980, 1530], 16, [1, .7, .3]))
    loop("wick/warm", S.hull(0.6 * coil + 0.7 * heat, 1400, 0.4) + 0.07 * tick, -24, "Ship", 5)
    xs = []
    for i, (f, d, valve) in enumerate(((94, 2.6, 260), (61, 3.6, 180), (128, 2.0, 340), (76, 3.1, 220)), 1):
        n = f"down{i}"
        fall = [(0, 1), (0.15, 1), (d * 0.5, 0.52), (d * 0.85, 0.2), (d, 0.14)]
        run = motor(n, d, f, 9, 0.01, 0.25, fall, 1800, 1.0)
        rush = norm(S.sweep(noise(d, n + "a", -3), env(d, [(0, 1800), (d * 0.5, 600), (d, 120)])))
        e = env(d, [(0, 0), (0.04, 1), (d * 0.4, 0.55), (d * 0.8, 0.12), (d, 0)])
        x = mix((S.latch(n, 0.8, [(0, 92, valve, .7)], 1400), 0, 0.55), ((0.85 * run + 0.3 * rush) * e, 0.02, 0.7),
                *[(metal(f"{n}k{k}", 900 * m, 3600, 5, 0.02, 1.0), d * a, 0.05) for k, (a, m) in enumerate(((0.55, 1), (0.78, 1.2), (0.97, 0.9)))])
        xs.append(0.6 * x + 0.4 * S.hull(x, 1500, 0.6, 3))
    takes("wick/down", xs, "Ship", -7, 1.2, 5)
    loop("wick/glass", glass_note(24, "glass", 1318) + 0.05 * unit(band(noise(24, "glassn", -3), 500, 3000)), -38, "Ship", 3)
    crack = mix((burst("snuff", 0.0018, 900, 7000, 0.0002), 0, 1), (metal("snuff", 1450, 7200, 9, 0.030, 1.8, 0.4), 0, 0.5), (thud("snuff", 135, 0.03), 0.001, 0.8), (burst("snuffb", 0.0015, 1200, 6500, 0.0002), 0.045, 0.45),
                (rattle("snuff", 9, 0.35, 2100, 6500, 0.008), 0.05, 0.12), (air("snuff", [(0, 0), (0.08, 1), (0.5, 0.5), (1.7, 0)], 300, 2400, 0.2, -4), 0.06, 0.14))
    takes("wick/snuffed", [room(crack, 0.5, "wickbay", 0.16, 2600)], "Ship", -5, 1.4, 6)
    # the first pump: two tries, then it holds, and air begins to move
    d = 4.6
    x = np.zeros(len(t(d)))
    r, at, gap = rng("arrive"), 0.12, 0.62
    while at < d - 0.6:
        lv = min(1, 0.55 + 0.1 * at) * float(env(d, [(0, 1), (3, 1), (d - 0.4, 0), (d, 0)])[int(at * SR)])
        S.put(x, thud(f"ar{at:.2f}", 74 * r.uniform(0.95, 1.05), 0.045, 0.7), at, 0.8 * lv)
        S.put(x, air(f"ar{at:.2f}", [(0, 0), (0.05, 1), (0.22, 0)], 160, 1100, 0.3, -4), at + 0.03, 0.4 * lv)
        gap = max(0.19, gap * 0.84)
        at += gap * r.uniform(0.94, 1.06)
    hum = motor("arh", d, 88, 8, 0.01, 0.5, [(0, 0.3), (1.0, 0.45), (2.6, 1), (d, 1)], 1500) * env(d, [(0, 0), (0.8, 0.1), (2.6, 0.5), (3.4, 0.5), (d, 0)])
    vent = norm(band(noise(d, "arv", -4), 150, 1800)) * env(d, [(0, 0), (1.6, 0), (3, 0.5), (3.6, 0.5), (d, 0)])
    x = x + 0.5 * hum + 0.35 * vent
    S.put(x, S.latch("arl", 0.8, [(0, 88, 230, .7)], 1300), 0, 0.5)
    takes("wick/arrive", [0.6 * x + 0.4 * S.hull(x, 1300, 0.6, 3)], "Ship", -6, 1.2, 5)
    strain()
    # an ember left alone: glass giving up its heat, a few small ticks and a breath
    d, r = 2.4, rng("ember")
    ticks = [(metal(f"em{k}", 1700 * r.uniform(0.9, 1.3), 5200, 4, 0.012, 1.2), a, g) for k, (a, g) in enumerate(((0, .8), (0.31, .35), (0.52, .5), (0.98, .22), (1.52, .12)))]
    takes("wick/ember", [room(mix((thud("em", 118, 0.05, 0.4), 0, 0.5), *ticks, (glass_note(d, "em", 1318) * np.exp(-t(d) / 0.45) * np.minimum(1, t(d) / 0.05) * env(d, [(0, 1), (2, 0.2), (d, 0)]), 0.02, 0.035)), 0.8, "ember", 0.2, 2600)], "Ship", -12, 1.0, 4)


# ---------------------------------------------------------------- small machines in rooms


def place():
    T = 16
    fan = unit(S.flow(T, "term", [(220, -3), (440, 0), (900, -4), (1800, -10), (3400, -18)], .12, .7))
    hum = unit(S.buzz(T, 100, "termh", [1, .5, .3, .2, .1], .5))
    loop("place/terminal", band(fan + 0.45 * hum, 80, 3500), -30, radius=1.5, gain=-6)
    vent = unit(S.flow(T, "vent", [(120, -2), (240, 0), (480, -1), (950, -5), (1900, -11), (3800, -19)], .2, 1.1))
    duct = unit(S.ring(noise(T, "ventd", -3), [141, 263, 417, 702], 6, [1, .8, .5, .3]))
    loop("place/vent", band(vent + 0.45 * duct, 70, 4000), -27, radius=2.5, gain=-3)


# ---------------------------------------------------------------- airlocks


def lock():
    T = 12
    air_flow = unit(S.flow(T, "lockf", [(300, -8), (600, -3), (1200, 0), (2400, -3), (4800, -10)], .18, .9))
    pipe = unit(S.ring(noise(T, "lockp", -3), [212, 394, 655], 7, [1, .7, .4]))
    pump, _ = buzz_motor("lockm", T, 47, 610, 0.3, 0.05 * unit(noise(T, "lockg", -2)), 2400)
    loop("lock/pump", band(0.8 * air_flow + 0.5 * pipe + 0.55 * unit(pump), 60, 6000), -24, radius=1.5)
    # The air of a room gone through an open door: a blast that thins and drops as there is less to carry it.
    d = 2.2
    rush = air("lockr", [(0, 0), (0.03, 1), (0.35, 0.7), (1.1, 0.15), (d - 0.1, 0)], 90, 2600, 0.3, -5)
    takes("lock/rush", [mix((rush, 0, 1.0), (thud("lockr", 62, 0.12, 0.8), 0, 0.7), (S.rattle("lockr", 0.9, 380, 24, 0.25, 9), 0.05, 0.08))], "Ship", -5, 2.2, 8)
    # With no air round the suit, a door is only what comes up through the boots and gloves.
    takes("lock/felt", [band(mix((thud(f"lf{i}", 74 + 9 * i, 0.07, 0.6), 0, 0.8), (thud(f"lfb{i}", 236 + 14 * i, 0.03, 0.6), 0.19, 0.5)), 40, 900) for i in (1, 2)], "Foot", -9, 0.9, 3)


# ---------------------------------------------------------------- the Cob, the ground rover


def rover():
    """Low and dull on purpose: a hum that is heard for a whole drive must not whine, and nothing here rings."""
    T, n = 10, "rover"
    # One very even shaft, so nothing flutters, with just enough above 150 Hz to be heard on small speakers.
    hum = unit(E.hum(T, 58, n, [.7, 1, .8, .4, .14, .05], 0.2)) + 0.12 * E.air(T, n, 240, 0.1)
    # Dark and quiet at the top, so the join needs many tries.
    S.save_loop(B, "rover/hum", band(hum, 35, 380, 3), dict(bus="World", loop=True, rms=-20, peak=-2, radius=3, gain=-9), 9)
    # Tyres on gravel and dust: the rumble of the ground, many small grains, now and then a stone.
    low = unit(band(noise(T, n + "low", -4), 60, 380)) * np.exp(0.18 * slow(T, n + "low", 6))
    grains = unit(band(S.scatter(T, n + "grain", 700, 0.7, 0.35), 180, 1300, 3)) * np.exp(0.15 * slow(T, n + "grain", 4))
    stones = unit(S.ring(band(S.scatter(T, n + "stone", 14, 0.6), None, 500), [190, 270, 390], 3))
    loop("rover/roll", band(low + 0.75 * grains + 0.16 * stones, 45, 1600, 3), -22, radius=3, gain=-7)
    # Springs taking up and the body coming down on them.
    xs = []
    for i, (body, spring, late) in enumerate(((64, 142, .07), (57, 127, .095), (72, 161, .055)), 1):
        k, x = f"{n}knock{i}", np.zeros(int(0.8 * SR))
        S.put(x, S.thump(k, body, 0.7, 0.06, 0.35, 0.5), 0, 1.0)
        S.put(x, S.strike(k, spring, 0.5, 0.035, 550, 0.4), 0.004, 0.3)
        S.put(x, S.thump(k + "b", body * 1.25, 0.5, 0.04, 0.3, 0.5), late, 0.45)
        xs.append(S.filt(x, None, 900))
    takes("rover/knock", xs, "World", -4, 1.2, 3, -3)


GROUPS = {f.__name__: f for f in (water, mining, suit, tool, weather, storms, cave, wick, knock, body, place, lock, rover)}


def run(name):
    B.items = {}
    GROUPS[name]()
    return B.items


if __name__ == "__main__":
    want, index = sys.argv[1:] or list(GROUPS), OUT / "more.json"
    if sys.argv[1:] and index.exists():
        B.items = json.loads(index.read_text())
    with Pool(4) as pool:
        for items in pool.imap(run, want, chunksize=1):
            B.items.update(items)
    B.close()
