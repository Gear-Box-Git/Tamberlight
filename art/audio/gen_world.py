"""Bank `world`: feet, doors, cargo, things you touch, interface, radio, place beds.

Run: python art/audio/gen_world.py            whole bank and world.json
     python art/audio/gen_world.py steps ui   only those groups, other sounds left as they are
"""
import json, subprocess, sys
from multiprocessing import Pool
import numpy as np
from scipy.signal import fftconvolve
from tl_audio import OUT, ROOT, SR, Bank, band, db, env, loop_xfade, modes, noise, reverb, rng, soft, t

B = Bank("world")

# ---------------------------------------------------------------- building blocks


def norm(x):
    return x / (np.abs(x).max() + 1e-12)


def slow(secs, name, fmax):
    """Periodic random drift with nothing above fmax Hz, unit deviation. For gusts and wobble."""
    n, r = int(round(secs * SR)), rng("slow" + name)
    k = np.arange(1, max(2, int(fmax * secs)) + 1)
    s = np.zeros(n // 2 + 1, complex)
    s[k] = (r.standard_normal(len(k)) + 1j * r.standard_normal(len(k))) / k ** 0.4
    x = np.fft.irfft(s, n)
    return x / x.std()


def mix(*parts, loop=None):
    """Lay (sound, start seconds, gain) on one track. loop=seconds folds the overhang to the start."""
    n = int(loop * SR) if loop else max(int(a * SR) + len(x) for x, a, _ in parts)
    y = np.zeros((n,) + parts[0][0].shape[1:])
    for x, a, g in parts:
        i = int(a * SR)
        while len(x):
            i %= n
            m = min(n - i, len(x))
            y[i:i + m] += x[:m] * g
            x, i = x[m:], i + m
    return y


def fold(x, secs):
    return mix((x, 0, 1), loop=secs)


def burst(name, dec, lo, hi, att=0.0008, tilt=0.0):
    """Noise that swells for att and dies with time constant dec."""
    secs = max(0.05, att + dec * 7)
    tt = t(secs)
    return norm(band(noise(secs, name, tilt), lo, hi) * np.minimum(1, tt / att) * np.exp(-np.maximum(0, tt - att) / dec))


def metal(name, lo, hi, n, dec, hard=1.0, slope=0.5):
    """Struck part: n inharmonic modes from lo to hi Hz, set off by a short rough contact."""
    r = rng("metal" + name)
    f = np.geomspace(lo, hi, n) * r.uniform(0.88, 1.13, n)
    d = dec * (lo / f) ** 0.45 * r.uniform(0.5, 1.4, n)
    ring = modes(dec * 6, f, d, (lo / f) ** slope * r.lognormal(0, 0.5, n), name)
    return norm(fftconvolve(ring, burst(name + "x", 0.0022 / hard, lo * 0.5, min(hi * 1.6, 16000)))[:len(ring)])


def thud(name, f=60, dec=0.06, dirt=0.4):
    """Weight arriving: low skin that sags in pitch, plus a dull slap."""
    tt = t(dec * 7)
    f = f * rng(name).uniform(0.92, 1.08)
    ph = np.cumsum(f * (1 + 0.8 * np.exp(-tt / 0.012))) / SR
    low = np.sin(2 * np.pi * ph) * np.exp(-tt / dec) * np.minimum(1, tt / 0.002)
    return norm(mix((low, 0, 1), (burst(name + "s", dec * 0.4, f, f * 7, 0.001, -4), 0, dirt)))


def grit(name, points, rate, lo, hi, size=0.0015, heavy=0.9):
    """Many small grains: gravel, dust, crackle. points shape how many fall when."""
    secs, r = points[-1][0], rng("grit" + name)
    n = int(round(secs * SR))
    p = np.cumsum(np.maximum(env(secs, points), 0)[:n])
    y = np.zeros(n)
    for f in np.geomspace(lo, hi, 6):
        k = max(1, int(rate * p[-1] / SR / 6))
        imp = np.zeros(n)
        np.add.at(imp, np.minimum(np.searchsorted(p, r.uniform(0, p[-1], k)), n - 1),
                  r.lognormal(0, heavy, k) * r.choice([-1, 1], k))
        g = burst(f"{name}{f:.0f}", size * r.uniform(0.6, 1.8), f * 0.7, f * 1.4, 0.0002)[:n]
        y += np.fft.irfft(np.fft.rfft(imp) * np.fft.rfft(g, n), n)
    return norm(y)


def motor(name, secs, f0, harm=8, wob=0.012, rough=0.5, pitch=None, hi=3000, roll=1.0):
    """Geared drive: wandering harmonics and noise chopped by the teeth. Whole cycles, so it loops."""
    r = rng("motor" + name)
    f = f0 * (1 + wob * slow(secs, name, 7) + wob * 0.5 * slow(secs, name + "b", 25))
    if pitch:
        f = f * env(secs, pitch)
    ph = np.cumsum(f) / SR
    ph *= max(1, round(ph[-1])) / ph[-1]
    y = sum(r.uniform(0.3, 1) / k ** roll * (1 + 0.35 * slow(secs, f"{name}{k}", 5))
            * np.sin(2 * np.pi * (k * ph + r.random())) for k in range(1, harm + 1))
    chop = (0.5 + 0.5 * np.cos(2 * np.pi * ph)) ** 2 + 0.4
    n = band(noise(secs, name + "n", -3), f0, hi) * chop * (1 + 0.25 * slow(secs, name + "c", 12))
    return norm(band(y / y.std() * (1 - rough) + n / n.std() * rough, f0 * 0.5, hi, 1))


def air(name, points, lo, hi, flutter=0.25, tilt=-2):
    """Gas through a gap: turbulent, never a flat hiss."""
    secs = points[-1][0]
    x = band(noise(secs, name, tilt), lo, hi) * (1 + flutter * slow(secs, name, 18))
    return norm(x * env(secs, points) ** 1.5)


def room(x, secs, name, wet, bright=3000):
    return reverb(x, secs, name, bright, wet)[:, 0]


def rattle(name, count, secs, lo, hi, dec=0.02, slow_down=1.6):
    """Loose parts settling: hits that spread out and fade."""
    r = rng("rattle" + name)
    at = np.sort(r.random(count)) ** slow_down * secs
    return mix(*[(metal(f"{name}{i}", lo * r.uniform(0.8, 1.3), hi, 5, dec, 1.5), a, r.uniform(0.3, 1) * (1 - 0.8 * a / secs))
                 for i, a in enumerate(at)])


# ---------------------------------------------------------------- saving


def loud(x):
    """Loudest 60 ms, low end discounted: roughly how strong a hit seems."""
    p = band(np.concatenate([x, np.zeros(SR // 10)]), 150, 9000, 1) ** 2
    return 10 * np.log10(np.convolve(p, np.ones(2880) / 2880).max() + 1e-12)


def takes(sid, xs, bus="World", peak=-3.0, drive=1.3, radius=4.0, gain=0.0, q=5):
    """Save one-shots matched in loudness; the spikiest take reaches peak. Tail cut 60 dB down."""
    out = []
    for x in xs:
        x = soft(norm(x), drive)
        x = band(np.concatenate([x, np.zeros(SR // 2)]), 25)[:len(x) + SR // 20]
        out.append(norm(x[:np.nonzero(np.abs(x) > 1e-3 * np.abs(x).max())[0][-1] + int(0.02 * SR)]))
    crest = [-loud(x) for x in out]
    for i, (x, c) in enumerate(zip(out, crest), 1):
        B.save(sid if len(out) == 1 else f"{sid}.{i}", x, bus=bus, peak=peak - max(crest) + c, radius=radius, gain=gain, quality=q)


def loop(sid, x, rms=-20, bus="World", radius=0.0, gain=0.0, q=4):
    """Seamless already; the codec is least exact at the ends, so start at a calm point near zero."""
    e = (np.diff(np.concatenate([x[-1:], x]), axis=0).reshape(len(x), -1) ** 2).sum(1)
    calm = band(e, None, 25) / e.mean() + (x.reshape(len(x), -1) ** 2).max(1) / (x ** 2).mean()
    x = np.roll(x, -int(np.argmin(calm)), axis=0)
    B.save(sid, x, bus=bus, loop=True, rms=rms, peak=-2, radius=radius, gain=gain, quality=q)


# ---------------------------------------------------------------- feet

# thump Hz and level, contact slap level and band, sole scuff level and band
SURF = {
    "deck":     dict(th=74, tl=1.0, sl=0.30, sb=(250, 2200), sc=0.05, cb=(500, 3000)),
    "grate":    dict(th=84, tl=1.0, sl=0.34, sb=(220, 1900), sc=0.05, cb=(500, 2800)),
    "concrete": dict(th=82, tl=0.75, sl=0.60, sb=(350, 3800), sc=0.13, cb=(1200, 7000)),
    "tile":     dict(th=95, tl=0.60, sl=0.75, sb=(700, 6500), sc=0.06, cb=(1500, 8000)),
    "dust":     dict(th=62, tl=0.70, sl=0.16, sb=(180, 1500), sc=0.10, cb=(700, 4500)),
    "stone":    dict(th=78, tl=0.70, sl=0.60, sb=(450, 4500), sc=0.12, cb=(1000, 7500)),
    "wood":     dict(th=90, tl=0.70, sl=0.40, sb=(300, 3000), sc=0.08, cb=(700, 5000)),
}


def contact(n, surf, toe, hard):
    """One part of the boot meeting the surface."""
    s, r = SURF[surf], rng("contact" + n)
    b = r.uniform(0.85, 1.2)
    p = [(thud(n, s["th"] * 1.12 * (1.25 if toe else 1) * r.uniform(0.9, 1.1), (0.020 if toe else 0.030) * r.uniform(0.8, 1.2)), 0, s["tl"] * (0.36 if toe else 0.55)),
         (burst(n + "slap", (0.006 if toe else 0.009) * r.uniform(0.7, 1.3), s["sb"][0], s["sb"][1] * b, 0.0008, -3), 0, s["sl"] * r.uniform(0.75, 1.2))]
    if surf == "deck":
        p += [(metal(n, 105, 900, 9, 0.065, 0.35, 0.8), 0.001, 0.75), (metal(n + "u", 420, 2600, 6, 0.03, 0.7), 0.002, 0.10 * hard)]
    if surf == "grate":
        # heavy bars under a boot: a short, low clunk, and one or two of them knock in their frame. Long high notes sound like glass
        p += [(metal(n, 165, 820, 8, 0.034, 0.45, 0.8), 0, 0.85), (metal(n + "bar", 118, 420, 4, 0.045, 0.4), 0.001, 0.5),
              (rattle(n, r.integers(2, 4), 0.055, 260, 1300, 0.009), 0.016, 0.24 * hard)]
    if surf == "tile":
        p += [(metal(n, 900, 5200, 7, 0.010, 1.6), 0, 0.35)]
    if surf == "stone":
        p += [(metal(n, 520, 3600, 6, 0.007, 1.2), 0, 0.3)]
    if surf == "wood":
        p += [(metal(n, 125, 1500, 9, 0.034, 0.5, 0.7), 0, 0.85)]
    grains = {"dust": (1500, 0.55, 700, 6000), "stone": (420, 0.28, 1500, 9000), "concrete": (170, 0.13, 1800, 9000), "wood": (50, 0.05, 1500, 6000)}
    if surf in grains:
        rate, lv, lo, hi = grains[surf]
        d = r.uniform(0.07, 0.12) * (1.5 if surf == "dust" else 1)
        p.append((grit(n, [(0, 0.5), (0.012, 1), (d * 0.5, 0.35), (d, 0)], rate * hard * r.uniform(0.7, 1.3), lo, hi), 0, lv * r.uniform(0.8, 1.25)))
    return mix(*p)


def step(surf, kind, i):
    n = f"{surf}_{kind}{i}"
    r, s, run = rng("step" + n), SURF[surf], kind == "run"
    gap = r.uniform(0.026, 0.052) if run else r.uniform(0.085, 0.145)
    heel, toe = r.uniform(0.8, 1.0), r.uniform(0.35, 0.7) if not run else r.uniform(0.65, 1.0)
    d = gap + r.uniform(0.03, 0.07)
    scuff = air(n + "scuff", [(0, 0.2), (gap * 0.8, r.uniform(0.4, 1)), (gap + 0.01, 1), (d, 0)], *s["cb"], 0.5)
    p = [(contact(n + "h", surf, False, 1.3 if run else 1), 0, heel), (contact(n + "t", surf, True, 1.2 if run else 0.9), gap, toe),
         (scuff, 0.004, s["sc"] * r.uniform(0.7, 1.4))]
    if run:
        p.append((thud(n + "body", 68, 0.034, 0.5), 0.006, 0.45))
    if r.random() < 0.6:                                    # trouser leg or a buckle, barely there
        p.append((air(n + "gear", [(0, 0), (0.03, 1), (0.09, 0)], 1200, 5000, 0.6), gap * r.uniform(0.3, 1), 0.02))
    x = mix(*p)
    if run:                                                 # the foot leaves at once: choke the ring
        x = x * env(len(x) / SR, [(0, 1), (0.13, 1), (0.30, 0.12), (1, 0)])
    return x


def land(surf, i):
    n = f"{surf}_land{i}"
    r = rng(n)
    p = [(thud(n, 56, 0.06, 0.6), 0.004, 0.75), (contact(n + "a", surf, False, 1.6), 0, 1), (contact(n + "b", surf, False, 1.6), r.uniform(0.014, 0.04), 0.85),
         (contact(n + "c", surf, True, 1.2), r.uniform(0.07, 0.11), 0.5),
         (rustle(n, 0.30, 2), 0.05, 0.10), (rattle(n + "kit", 4, 0.14, 1300, 5000, 0.010), 0.06, 0.05)]
    if surf in ("dust", "stone"):
        p.append((grit(n + "spray", [(0, 0), (0.05, 1), (0.15, 0.4), (0.4, 0)], 500, 1500, 8000), 0.03, 0.2))
    return mix(*p)


def rustle(n, secs, strokes):
    """Heavy woven suit rubbing: a few overlapping strokes with a fibrous edge."""
    r, p = rng("rustle" + n), []
    for k in range(strokes):
        d = secs * r.uniform(0.45, 0.8)
        c = r.uniform(0.25, 0.6) * d
        x = air(f"{n}r{k}", [(0, 0), (c, 1), (d, 0)], r.uniform(300, 700), r.uniform(2500, 5000), 0.45, -4)
        g = grit(f"{n}g{k}", [(0, 0), (c, 1), (d, 0)], 900, 900, 6000, 0.001)
        p.append((x + 0.35 * g, (secs - d) * k / max(1, strokes - 1), r.uniform(0.6, 1)))
    return norm(mix(*p))


def steps():
    for s in SURF:
        takes(f"step/{s}_walk", [step(s, "walk", i) for i in range(1, 7)], "Foot", -4, 1.5, 2.0, -5)
        takes(f"step/{s}_run", [step(s, "run", i) for i in range(1, 7)], "Foot", -3, 1.8, 3.0, -2)
        takes(f"step/{s}_land", [land(s, i) for i in (1, 2, 3)], "Foot", -3, 2.0, 4.0)


def ladder(i):
    n, r = f"ladder{i}", rng(f"ladder{i}")
    hand = mix((burst(n + "g", 0.012, 300, 2500, 0.002, -3), 0, 0.5), (metal(n + "h", 260, 1300, 6, 0.028, 0.5), 0, 0.2))
    return mix((hand, 0, 0.6), (thud(n, 105, 0.025), r.uniform(0.05, 0.12), 0.8), (metal(n, 185 * r.uniform(0.9, 1.15), 1150, 8, 0.036, 0.5, 0.8), r.uniform(0.05, 0.12), 0.5),
               (rustle(n, 0.2, 1), 0, 0.09), (rattle(n, 2, 0.06, 320, 1400, 0.01), 0.13, 0.1))


def breath(name, cycle, count, depth):
    """Mask breathing. Every breath is its own noise, length and throat; a valve ticks at each turn."""
    secs, r, p, at = cycle * count, rng(name), [], 0.12
    lens = r.normal(1, 0.07, count)
    lens *= (secs - 0.0) / (lens.sum() * cycle)
    for i, m in enumerate(lens * cycle):
        a, din, dout = r.uniform(0.8, 1.05), m * r.uniform(0.34, 0.39), m * r.uniform(0.42, 0.5)
        for kind, start, d, forms, lv in (("in", at, din, ((620, 0.8), (1500, 1.0), (2900, 0.17), (4600, 0.05)), 0.75),
                                          ("out", at + din + m * r.uniform(0.03, 0.07), dout, ((330, 1.0), (760, 0.8), (1500, 0.36), (2600, 0.10)), 1.0)):
            src, tt = noise(d, f"{name}{kind}{i}", -1), t(d) / d
            x = 0.05 * band(src, 300, 3500)
            for j, (f, g) in enumerate(forms):
                f *= r.uniform(0.93, 1.07)
                # the throat opens then closes: each colour peaks a little earlier or later
                x = x + g * band(src, f * 0.8, f * 1.25) * (0.6 + 0.4 * np.sin(np.pi * np.clip(tt + 0.06 * (j - 1.5), 0, 1)))
            pk = 0.55 if kind == "in" else 0.22
            e = np.where(tt < pk, np.sin(np.pi / 2 * tt / pk), np.cos(np.pi / 2 * (tt - pk) / (1 - pk))) ** (1.3 if kind == "in" else 1.6)
            p.append((x * e * (1 + 0.13 * depth * slow(d, f"{name}{kind}{i}", 14)), start, a * lv * r.uniform(0.9, 1.1)))
            p.append((burst(f"{name}v{kind}{i}", 0.004, 900, 3500), start - 0.015, 0.10 * a * r.uniform(0.4, 1)))
        at += m
    p.append((band(noise(secs, name + "bed", -3), 150, 2500), 0, 0.012))
    return mix(*p, loop=secs)


def feet():
    takes("foot/ladder", [ladder(i) for i in range(1, 6)], "Foot", -4, 1.4, 3, -3)
    takes("foot/cloth", [rustle(f"cloth{i}", 0.32 + 0.05 * (i % 4), 1 + i % 3) for i in range(1, 7)], "Foot", -10, 1.2, 1.5, -6)
    takes("foot/mag", [mix((burst(f"mag{i}s", 0.004, 400, 2600), 0, 0.45), (metal(f"mag{i}c", 300, 1500, 7, 0.018, 0.8), 0.002, 0.35),
                           (thud(f"mag{i}", 70, 0.04), 0.006, 1), (metal(f"mag{i}d", 115, 900, 8, 0.09, 0.4, 0.8), 0.006, 0.7),
                           (motor(f"mag{i}hum", 0.16, 120, 5, 0.02, 0.4, hi=900) * env(0.16, [(0, 0), (0.01, 1), (0.16, 0)]), 0.008, 0.12)) for i in range(1, 5)], "Foot", -3, 1.5, 3, -3)
    takes("foot/grab", [mix((burst(f"grab{i}", 0.014, 250, 2600, 0.002, -3), 0, 0.9), (thud(f"grab{i}", 120, 0.022), 0, 0.6),
                            (metal(f"grab{i}", 170, 1000, 7, 0.036, 0.4, 0.8), 0.002, 0.4), (rustle(f"grab{i}", 0.3, 2), 0.02, 0.18)) for i in (1, 2, 3)], "Foot", -5, 1.3, 2, -4)
    loop("foot/breath_calm", breath("calm", 4.3, 5, 0.6), -24, "Foot", gain=-6)
    loop("foot/breath_hard", breath("hard", 1.75, 10, 1.3), -20, "Foot", gain=-3)


# ---------------------------------------------------------------- doors and lifts


def slide(n, secs, f, lo=120, hi=2200, spin=(0.35, 1.0, 0.45)):
    """Powered door travelling: drive, rollers on a track."""
    e = env(secs, [(0, 0), (0.09, 0.8), (secs * 0.5, 1), (secs * 0.88, 0.75), (secs, 0)])
    m = motor(n, secs, f, 9, 0.012, 0.35, [(0, spin[0]), (0.22 * secs, spin[1]), (0.8 * secs, spin[1]), (secs, spin[2])], hi)
    rol = band(noise(secs, n + "roll", -5), lo, hi) * (1 + 0.5 * slow(secs, n + "roll", 30))
    return norm((0.45 * m + norm(rol)) * e)


def solenoid(n, f=600):
    return mix((burst(n, 0.003, 900, 6000), 0, 0.6), (metal(n, f, f * 7, 8, 0.03, 1.3), 0, 0.5), (thud(n, 130, 0.015), 0.002, 0.7))


def slam(n, f=52, dec=0.09, lo=110, ring=0.16):
    return mix((thud(n, f, dec), 0, 1), (metal(n, lo, lo * 9, 12, ring, 0.45, 0.8), 0.001, 0.55), (metal(n + "e", lo * 5, lo * 32, 9, ring * 0.35, 1), 0, 0.12), (burst(n + "p", 0.012, 200, 3000, 0.001, -3), 0, 0.3))


def hydraulic(n, secs):
    m = motor(n, secs, 97, 14, 0.008, 0.45, hi=2600, roll=0.7)
    whine = motor(n + "w", secs, 415, 3, 0.006, 0.3, hi=2500)
    flow = band(noise(secs, n + "f", -2), 500, 5000) * (1 + 0.3 * slow(secs, n + "f", 9))
    low = band(noise(secs, n + "l", -5), 35, 160)
    return norm(m) * 0.6 + norm(whine) * 0.14 * (1 + 0.3 * slow(secs, n, 2)) + norm(flow) * 0.22 + norm(low) * 0.7


def great_door(n, secs):
    m = motor(n, secs, 52, 16, 0.01, 0.5, hi=1800, roll=0.6)
    rol = band(noise(secs, n + "r", -5), 40, 900) * (1 + 0.35 * slow(secs, n + "r", 14))
    r = rng(n)
    links = [(metal(f"{n}k{i}", 240 * r.uniform(0.8, 1.3), 2600, 7, 0.05, 0.6), (i + r.uniform(-0.18, 0.18)) * secs / int(secs * 5.2), r.uniform(0.25, 1)) for i in range(int(secs * 5.2))]
    return norm(m) * 0.5 + norm(rol) * 0.9 + mix(*links, loop=secs) * 0.10


def doors():
    takes("door/ship_open", [room(mix((solenoid("so1"), 0, 0.55), (solenoid("so2", 420), 0.09, 0.45),
          (air("so", [(0, 0), (0.02, 1), (0.12, 0.45), (0.6, 0)], 500, 6500), 0.07, 0.32), (slide("so", 0.95, 88), 0.2, 0.42),
          (slam("so", 62, 0.06, 170, 0.09), 1.10, 0.9), (rattle("so", 5, 0.25, 600, 3500), 1.15, 0.10)), 0.35, "ship", 0.14)], radius=5)
    takes("door/ship_close", [room(mix((solenoid("sc1", 480), 0, 0.4), (slide("sc", 0.8, 92), 0.05, 0.42), (slam("sc", 50, 0.09, 125, 0.13), 0.80, 1),
          (solenoid("sc2", 420), 0.95, 0.5), (solenoid("sc3", 390), 1.03, 0.45), (air("sc", [(0, 0), (0.03, 1), (0.3, 0)], 300, 3500), 0.86, 0.22),
          (rattle("sc", 4, 0.2, 500, 3000), 0.9, 0.08)), 0.35, "ship", 0.14)], radius=5)
    bolts = [(slam(f"al{i}", 72, 0.05, 190, 0.10), a, 0.7) for i, a in enumerate((0.0, 0.31, 0.58, 5.35, 5.62))]
    gas = mix((air("al1", [(0, 0), (0.06, 1), (0.7, 0.75), (1.8, 0.28), (3.0, 0)], 900, 7500, 0.2), 0, 0.5),
              (air("al2", [(0, 0), (0.15, 1), (1.0, 0.7), (2.4, 0.3), (3.2, 0)], 180, 1200, 0.35, -4), 0, 0.8))
    takes("door/airlock", [room(mix(*bolts, (gas, 0.75, 0.5), (slide("al", 1.75, 61, 60, 1600), 3.4, 0.45), (slam("al", 41, 0.14, 88, 0.22), 5.08, 1.1),
          (rattle("al", 7, 0.5, 450, 3000), 5.2, 0.09)), 0.7, "lock", 0.2)], radius=7)
    loop("door/ramp_loop", hydraulic("ramp", 8), radius=8)
    takes("door/ramp_end", [room(mix((hydraulic("rampend", 0.5) * env(0.5, [(0, 0), (0.03, 1), (0.15, 0.8), (0.5, 0)]), 0, 0.22), (slam("re", 38, 0.13, 74, 0.24), 0.12, 1.1), (slam("re2", 47, 0.08, 96, 0.15), 0.27, 0.5),
          (air("re", [(0, 0), (0.05, 1), (0.9, 0)], 700, 6000), 0.35, 0.16), (rattle("re", 4, 0.4, 210, 1200, 0.02), 0.2, 0.13)), 0.8, "ramp", 0.15)], radius=9)
    loop("door/hangar_loop", fold(room(great_door("hang", 10), 2.5, "hangar", 0.35, 3200), 10), radius=20, q=8)
    takes("door/hangar_end", [room(mix((great_door("hangend", 1.0) * env(1.0, [(0, 0), (0.03, 0.8), (0.4, 0.5), (1, 0)]), 0, 0.2), (slam("he", 44, 0.18, 108, 0.32), 0.35, 1.1), (slam("he2", 42, 0.12, 83, 0.25), 0.62, 0.45),
          (rattle("he", 9, 0.9, 300, 2400, 0.05), 0.45, 0.12), (solenoid("he", 300), 1.45, 0.3), (air("he", [(0, 0), (0.08, 1), (1.1, 0)], 400, 4500), 1.4, 0.10)), 3.2, "hangar", 0.3, 2200)], radius=20)
    takes("door/shop", [room(mix((metal("shl", 700, 4500, 7, 0.02, 1.2), 0, 0.3), (thud("shl", 140, 0.02), 0, 0.3),
          (slide("sh", 0.75, 47, 180, 3200, (0.5, 1, 0.6)), 0.06, 0.4), (rattle("shg", 12, 0.7, 1500, 6500, 0.012, 1), 0.08, 0.12),
          (contact("shc", "wood", False, 1), 0.80, 0.9), (contact("shc2", "wood", True, 1), 0.88, 0.3), (rattle("sh", 5, 0.2, 1200, 6000, 0.014), 0.81, 0.18)), 0.4, "shop", 0.14)], radius=4)


def lifts():
    n, secs = "lift", 9
    x = norm(motor(n, secs, 64, 10, 0.006, 0.4, hi=1400, roll=0.9)) * 0.45 + norm(band(noise(secs, n + "a", -5), 40, 700) * (1 + 0.3 * slow(secs, n + "a", 6))) * 0.8 \
        + norm(band(noise(secs, n + "s", -3), 900, 4000) * (1 + 0.4 * slow(secs, n + "s", 3))) * 0.06
    loop("lift/loop", fold(room(x, 0.4, "lift", 0.2), secs), -22, radius=4)
    e = motor("ls", 0.7, 64, 10, 0.006, 0.45, [(0, 1), (0.7, 0.3)], 1400) * env(0.7, [(0, 0), (0.03, 0.8), (0.4, 0.5), (0.7, 0)])
    takes("lift/stop", [room(mix((e, 0, 0.35), (air("ls", [(0, 0), (0.1, 1), (0.5, 0)], 300, 2500), 0.2, 0.12), (slam("ls", 55, 0.08, 120, 0.12), 0.62, 1), (solenoid("ls", 380), 0.80, 0.4),
          (thud("ls2", 38, 0.10), 0.86, 0.35), (rattle("ls", 4, 0.3, 500, 2800), 0.7, 0.08)), 0.4, "lift", 0.18)], radius=4)


# ---------------------------------------------------------------- hands and cargo


def snap(n, f, body, g=0.6):
    """Small control: contact spring, then the housing."""
    return mix((burst(n, 0.0016, 1500, 9000, 0.0003), 0, 0.6), (metal(n, f, f * 5, 6, 0.010, 1.8), 0, g), (thud(n, body, 0.010), 0.001, 0.6))


def ratchet(n, count, gap, f, var=0.12):
    r, a, p = rng("ratchet" + n), 0.0, []
    for i in range(count):
        p.append((snap(f"{n}{i}", f * r.uniform(0.92, 1.08), 190), a, r.uniform(0.6, 1)))
        a += gap * r.normal(1, var)
    return mix(*p)


def use():
    r = rng("use")
    takes("use/switch", [mix((snap(f"sw{i}", 1500 * r.uniform(0.8, 1.2), 210), 0, 0.35), (snap(f"swb{i}", 1150 * r.uniform(0.85, 1.2), 170), r.uniform(0.018, 0.04), 1)) for i in range(1, 5)], peak=-6, radius=1.5, gain=-4)
    takes("use/lever", [mix((snap(f"lv{i}", 900, 160), 0, 0.4), (air(f"lv{i}", [(0, 0), (0.05, 1), (d, 0.6), (d + 0.03, 0)], 400, 3000, 0.6), 0.02, 0.10), (ratchet(f"lv{i}", 4, d / 4, 1100), 0.03, 0.16),
          (slam(f"lv{i}", 95, 0.03, 260, 0.05), d + 0.03, 1), (rattle(f"lv{i}", 3, 0.08, 900, 4000, 0.012), d + 0.05, 0.12)) for i, d in ((1, 0.20), (2, 0.26))], peak=-4, radius=2, gain=-2)
    takes("use/button", [mix((burst(f"bt{i}", 0.004, 400, 2600, 0.001, -3), 0, 0.6), (thud(f"bt{i}", 175, 0.011), 0, 0.8), (snap(f"btu{i}", 1300 * r.uniform(0.85, 1.15), 230), r.uniform(0.06, 0.095), 0.35)) for i in (1, 2, 3)], peak=-7, radius=1.5, gain=-4)
    creak = lambda n, d, f: motor(n, d, f, 14, 0.09, 0.4, [(0, 1), (d * 0.6, 1.35), (d, 1.1)], 3500, 0.5) * env(d, [(0, 0), (d * 0.3, 1), (d, 0)])
    takes("use/seat_in", [mix((rustle("si", 0.55, 3), 0, 0.30), (thud("si", 66, 0.06, 0.6), 0.17, 1), (air("si", [(0, 0), (0.05, 1), (0.45, 0)], 250, 1800, 0.3, -4), 0.19, 0.28), (creak("si", 0.22, 83), 0.26, 0.10), (ratchet("si", 2, 0.05, 700), 0.56, 0.35))], peak=-5, radius=2, gain=-3)
    takes("use/seat_out", [mix((ratchet("sx", 1, 0.05, 700), 0, 0.4), (creak("sx", 0.2, 96), 0.08, 0.10), (rustle("sx", 0.6, 3), 0.06, 0.45), (air("sx", [(0, 0), (0.2, 1), (0.5, 0)], 250, 1500, 0.3, -4), 0.14, 0.18), (contact("sxf", "deck", False, 1), 0.52, 0.55))], peak=-6, radius=2, gain=-3)
    takes("use/harness", [mix((rustle("hn", 0.7, 3), 0, 0.22), (air("hn", [(0, 0), (0.1, 1), (0.35, 0)], 1500, 7000, 0.7), 0.05, 0.10), (snap("hn1", 1250, 200), 0.44, 0.8), (slam("hn1", 140, 0.018, 420, 0.03), 0.442, 0.5),
          (snap("hn2", 1100, 190), 0.80, 0.85), (slam("hn2", 130, 0.018, 390, 0.03), 0.802, 0.5), (ratchet("hn", 5, 0.055, 1500), 1.02, 0.28), (rustle("hnb", 0.35, 1), 1.0, 0.18))], peak=-5, radius=2, gain=-3)


def cargo():
    r = rng("cargo")
    box = lambda n, f=66, d=0.07: mix((thud(n, f, d), 0, 1), (metal(n, 130, 1100, 10, 0.055, 0.4, 0.8), 0, 0.6), (burst(n, 0.014, 250, 3200, 0.001, -3), 0, 0.4), (rattle(n, 4, 0.12, 700, 3500, 0.014), 0.02, 0.12))
    takes("crate/lift", [mix((rattle(f"cl{i}", 3, 0.06, 300, 1300, 0.014), 0, 0.3), (snap(f"cl{i}", 700, 150), 0.02, 0.35), (grit(f"cl{i}", [(0, 0), (0.05, 1), (d, 0.5), (d + 0.05, 0)], 1400, 350, 3000, 0.003), 0.08, 0.24),
          (rustle(f"cl{i}", 0.5, 2), 0.05, 0.22), (box(f"cl{i}", 84, 0.04), 0.1 + d, 0.6), (rattle(f"clb{i}", 4, 0.25, 230, 1200, 0.015), 0.15 + d, 0.10)) for i, d in ((1, 0.2), (2, 0.27))], radius=3, peak=-4, gain=-2)
    takes("crate/set", [mix((box(f"cs{i}", 54, 0.08), 0, 1), (box(f"csb{i}", 74, 0.045), r.uniform(0.06, 0.13), r.uniform(0.35, 0.6)), (grit(f"cs{i}", [(0, 1), (0.1, 0.3), (0.16, 0)], 700, 500, 4000, 0.002), 0.1, 0.12), (rattle(f"csc{i}", 3, 0.2, 240, 1200, 0.014), 0.12, 0.09)) for i in (1, 2, 3)], radius=4, drive=1.8)
    takes("crate/strap", [mix((air("cw", [(0, 0), (0.06, 1), (0.3, 0.8), (0.36, 0)], 900, 6500, 0.6), 0, 0.22), (rattle("cw", 3, 0.1, 420, 2000, 0.014), 0.32, 0.3), (ratchet("cw", 4, 0.075, 950), 0.5, 0.75), (ratchet("cw2", 4, 0.11, 900), 0.95, 0.9),
          (motor("cwt", 0.5, 74, 12, 0.08, 0.6, [(0, 1), (0.5, 1.4)], 2200, 0.5) * env(0.5, [(0, 0), (0.35, 1), (0.5, 0)]), 0.95, 0.09), (slam("cw", 120, 0.022, 340, 0.04), 1.46, 1))], radius=3, peak=-4, gain=-2)
    takes("crate/unstrap", [mix((slam("cu", 115, 0.025, 360, 0.05), 0, 1), (snap("cu", 850, 170), 0.03, 0.5), (box("cu", 80, 0.04), 0.07, 0.35), (air("cu", [(0, 0), (0.05, 1), (0.25, 0.5), (0.5, 0)], 800, 6000, 0.7), 0.1, 0.2), (rattle("cu", 6, 0.4, 380, 1900, 0.014, 1.2), 0.32, 0.4))], radius=3, peak=-4, gain=-2)
    takes("crate/bump", [mix((box(f"cb{i}", 88 * r.uniform(0.9, 1.1), 0.04), 0, 1), (grit(f"cb{i}", [(0, 0.3), (0.05, 1), (r.uniform(0.1, 0.18), 0)], 900, 400, 3000, 0.003), 0.03, r.uniform(0.08, 0.2))) for i in (1, 2, 3)], radius=3, peak=-4, gain=-2)


# ---------------------------------------------------------------- interface and radio


def ui():
    def tone(n, f, d, att=0.004):
        """A small speaker cone, not a test tone: damped note, narrow breath around it, rolled off."""
        tt = t(d * 6)
        s = np.sin(2 * np.pi * f * tt) + 0.22 * np.sin(2 * np.pi * 2.01 * f * tt) * np.exp(-tt / d * 2)
        x = s * np.exp(-tt / d) * np.minimum(1, tt / att)
        return norm(mix((x, 0, 1), (burst(n, d * 0.8, f * 0.85, f * 1.2, att), 0, 0.45)))
    tick = lambda n, f=2300: mix((burst(n, 0.0022, f * 0.6, f * 1.6, 0.0004), 0, 1), (thud(n, 240, 0.006), 0, 0.5))
    s = lambda sid, pk, *p: takes("ui/" + sid, [band(mix(*p), 120, 5200)], "UI", pk, 1.0, 0)
    s("move", -20, (tick("m"), 0, 1))
    s("ok", -15, (tick("o", 1700), 0, 0.8), (tone("o", 392, 0.030), 0.004, 0.55))
    s("back", -16, (tick("b", 1200), 0, 0.8), (tone("b", 262, 0.028), 0.004, 0.5))
    s("refuse", -13, (tone("r1", 147, 0.05), 0, 0.9), (tick("r1", 900), 0, 0.5), (tone("r2", 139, 0.06), 0.13, 1), (tick("r2", 800), 0.13, 0.5))
    s("message", -14, (tick("g", 1800), 0, 0.5), (tone("g1", 494, 0.045, 0.008), 0.005, 0.6), (tone("g2", 494, 0.06, 0.008), 0.15, 0.7))
    s("paid", -12, (ratchet("p", 5, 0.034, 1500, 0.08), 0, 0.35), (snap("p", 800, 130), 0.21, 1), (thud("p", 105, 0.03), 0.212, 0.9), (tone("p", 220, 0.07), 0.215, 0.35))
    s("job", -13, (tick("j", 1500), 0, 0.7), (tone("j1", 294, 0.06, 0.01), 0.01, 0.6), (tick("j2", 1500), 0.17, 0.6), (tone("j2", 330, 0.11, 0.01), 0.175, 0.7), (tone("j3", 165, 0.12, 0.01), 0.175, 0.35))


def radio():
    crackle = lambda n, pts, rate: grit(n, pts, rate, 600, 2600, 0.0008, 1.1)
    f = lambda x: band(x, 380, 2900, 4)
    takes("radio/open", [f(mix((snap("ro", 1100, 300), 0, 0.8), (air("ro", [(0, 0), (0.008, 1), (0.05, 0.7), (0.16, 0.16), (0.22, 0)], 350, 3000, 0.4), 0.018, 0.6), (crackle("ro", [(0, 1), (0.12, 0)], 200), 0.02, 0.3)))], "Speech", -9, radius=0)
    takes("radio/close", [f(mix((snap("rc", 950, 280), 0, 0.5), (air("rc", [(0, 0), (0.006, 0.85), (0.13, 1), (0.15, 0.25), (0.2, 0)], 350, 3000, 0.4), 0.02, 0.7), (snap("rc2", 800, 260), 0.17, 0.6)))], "Speech", -9, radius=0)
    x = noise(8, "rh", -2) * (1 + 0.12 * slow(8, "rh", 4))
    loop("radio/hiss", f(norm(x) + 0.35 * crackle("rh", [(0, 1), (8, 1)], 28)), -30, "Speech")


# ---------------------------------------------------------------- beds (everything below is periodic)


def st(secs, name, tilt, lo, hi, wide=0.7):
    """Stereo noise in a band, partly shared between the ears, unit deviation."""
    c = noise(secs, name + "C", tilt)
    x = np.stack([c * (1 - wide) + noise(secs, name + s, tilt) * wide for s in "LR"], 1)
    x = band(x, lo, hi)
    return x / x.std()


def lvl(secs, name, fmax, depth):
    return db(depth * np.clip(slow(secs, name, fmax), -2.2, 2.2))[:, None]


def wind(secs, name, lo, hi, tilt, depth, gust=0.11, hollows=()):
    """Gusts open the top of the spectrum more than the bottom, and reach one ear before the other.
    hollows: Hz of openings that moan when the gust is strong enough."""
    g = np.clip(slow(secs, name, gust) + 0.35 * slow(secs, name + "q", gust * 5), -2, 2)
    e, y = np.geomspace(lo, hi, 8), np.zeros((int(secs * SR), 2))
    for c in (0, 1):
        x = noise(secs, f"{name}{c}", tilt)
        for j in range(7):
            gj = np.roll(g, int(SR * (0.35 * c + 0.07 * j)))
            y[:, c] += band(x, e[j], e[j + 1], 3) * db(gj * depth * (0.35 + j / 6) + 1.6 * slow(secs, f"{name}{c}{j}", 0.6 + 0.4 * j))
        for j, f in enumerate(hollows):
            gj = np.roll(g, int(SR * (0.35 * c + 0.2 * j)))
            h = band(x, f * 0.955, f * 1.045, 3)
            y[:, c] += h / h.std() * y[:, c].std() * 0.16 * db(np.minimum(8, gj * depth * 1.3 + 3.5 * slow(secs, f"{name}h{c}{j}", 0.35)))
    return y / y.std()


def murmur(secs, name, bright=1500):
    """A far crowd. The talkers come from gen_crowd.py; the room is long enough that no word survives."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ROOT / "art/audio/source/crowd.ogg"), "-f", "f32le", "-ac", "2", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "<f4").reshape(-1, 2).astype(float)
    x = np.roll(x, int(rng(name).uniform(0, 1) * len(x)), axis=0)[: int((secs + 2) * SR)]
    y = fold(reverb(band(loop_xfade(x, 2), 180, bright), 2.4, name, 1800, 1.0, 0.03), secs)
    return y / y.std()


def distant(secs, name, count, make, rev, lp, wet=0.92):
    """Unlike events at random times, far off: all level, all blurred, so none stands out."""
    r, p = rng("distant" + name), []
    for i in range(count):
        a = r.uniform(0.15, 0.85) * np.pi / 2
        x = make(f"{name}{i}", r)
        x = band(np.concatenate([x, np.zeros(SR // 5)]), 90, lp * r.uniform(0.6, 1.3), 1)
        x = x / 10 ** (loud(x) / 20) * db(r.uniform(-7, 0))
        p.append((np.stack([x * np.cos(a), x * np.sin(a)], 1), (i + r.uniform(0, 0.95)) * secs / count, 1))
    y = fold(reverb(mix(*p, loop=secs), rev, name, lp, wet, 0.03), secs)
    return y / y.std()


def work(n, r):
    k = r.integers(0, 5)
    if k == 0:
        return slam(n, r.uniform(50, 90), 0.06, r.uniform(110, 260), 0.15)
    if k == 1:
        return metal(n, r.uniform(300, 700), 3500, 9, 0.12)
    if k == 2:
        d = r.uniform(0.8, 2.2)
        return motor(n, d, r.uniform(70, 170), 8, 0.03, 0.6, [(0, 0.6), (0.3, 1), (d, 0.7)], 2000) * env(d, [(0, 0), (0.3, 1), (d * 0.7, 0.8), (d, 0)])
    if k == 3:
        return air(n, [(0, 0), (0.1, 1), (r.uniform(0.5, 1.4), 0)], 400, 4000)
    return rattle(n, 5, 0.6, 400, 2800, 0.04)


def traffic(n, r):
    """A far tram or cart: rises, leans down in pitch, goes."""
    d = r.uniform(4, 8)
    x = motor(n, d, r.uniform(85, 160), 9, 0.012, 0.65, [(0, 1.06), (d * 0.5, 1), (d, 0.9)], 1400, 0.8)
    return (x + 0.8 * norm(band(noise(d, n + "r", -5), 60, 600) * (1 + 0.4 * slow(d, n, 8)))) * np.sin(np.pi * t(d) / d) ** 2


def bed(sid, rms, gain, *layers, q=4):
    loop("bed/" + sid, sum(x * g for x, g in layers), rms, gain=gain, q=q)


def mono(x):
    """What has a place of its own in the world comes from one point."""
    return x.mean(1) if x.ndim > 1 else x


def hum(secs, name, f, wide=0.5):
    """Machine hum as narrow noise at a few multiples: alive, never a line."""
    y = sum(st(secs, f"{name}{k}", 0, f * k * 0.985, f * k * 1.015, wide) * lvl(secs, f"{name}{k}", 0.5, 1.5) / k for k in (1, 2, 3, 5))
    return y / y.std()


def bed_hangar():
    s = 42
    bed("hangar", -25, -2, (st(s, "ha", -5, 35, 420) * lvl(s, "ha", 0.12, 1.5), 1.0), (st(s, "hv", -4, 250, 2600, 0.9) * lvl(s, "hv", 0.2, 1.6), 0.30),
        (hum(s, "hh", 58), 0.28), (distant(s, "hw", 34, work, 3.8, 1300), 0.42), (st(s, "ht", 0, 3000, 9000, 1) * lvl(s, "ht", 0.3, 2), 0.012))


def bed_ring_hall():
    s = 38
    bed("ring_hall", -26, 0, (st(s, "ra", -5, 40, 500) * lvl(s, "ra", 0.15, 1.4), 1.0), (st(s, "rv", -4, 300, 3000, 0.9) * lvl(s, "rv", 0.25, 1.4), 0.26), (hum(s, "rh", 74), 0.2),
        (murmur(s, "rm", 1300), 0.24), (distant(s, "rw", 26, lambda n, r: contact(n, r.choice(["tile", "deck"]), r.random() < 0.5, 1) if r.random() < 0.7 else work(n, r), 2.2, 1400), 0.22))


def bed_flat():
    s = 36
    bed("flat", -30, -4, (st(s, "fa", -6, 40, 300) * lvl(s, "fa", 0.12, 1.4), 1.0), (st(s, "fv", -4, 250, 4500, 0.8) * lvl(s, "fv", 0.3, 1.3), 0.26), (hum(s, "fh", 49), 0.3),
        (distant(s, "fw", 12, lambda n, r: traffic(n, r) if r.random() < 0.5 else contact(n, "wood", False, 1), 1.0, 320), 0.3), q=6)


def bed_vantry_street():
    s = 44
    bed("vantry_street", -24, -3, (wind(s, "vs", 45, 2600, -5, 3.2, 0.09, (188, 251)), 0.62), (murmur(s, "vm"), 0.55), (distant(s, "vt", 9, traffic, 3.0, 700), 0.42),
        (st(s, "vr", -5, 40, 260), 0.45), (distant(s, "vk", 30, lambda n, r: work(n, r) if r.random() < 0.45 else contact(n, "stone", r.random() < 0.5, 1), 1.8, 1700), 0.16),
        (st(s, "vh", -1, 2500, 8000, 1) * lvl(s, "vh", 0.25, 2.5), 0.02))


def bed_vantry_pad():
    s = 42
    bed("vantry_pad", -24, -2, (wind(s, "vp", 40, 4200, -5, 4.0, 0.1, (143, 214, 322)), 0.9), (distant(s, "vpt", 7, traffic, 4.0, 500), 0.35), (st(s, "vpr", -6, 32, 180) * lvl(s, "vpr", 0.1, 2), 0.5),
        (murmur(s, "vpm", 900), 0.10), (distant(s, "vpk", 16, work, 3.5, 900), 0.15))


def bed_clinic():
    s = 36
    # a soft pump, its strokes uneven in time and weight, so it reads as equipment and not as a beat
    r, a, p = rng("clinic"), 0.0, []
    while a < s - 1.2:
        d = r.uniform(0.9, 1.5)
        p.append((air(f"cp{a:.2f}", [(0, 0), (d * 0.45, 1), (d, 0)], 220, r.uniform(900, 1500), 0.15, -4), a, r.uniform(0.5, 1)))
        a += d + r.uniform(0.35, 1.0)
    pump = fold(reverb(mix(*p, loop=s), 0.5, "clinic", 2500, 0.6), s)
    bed("clinic", -31, -1, (st(s, "ca", -5, 60, 500) * lvl(s, "ca", 0.15, 1.2), 1.0), (st(s, "cv", -3, 400, 4500, 0.9) * lvl(s, "cv", 0.25, 1.2), 0.22), (hum(s, "ch", 98), 0.14),
        (pump / pump.std(), 0.20), (distant(s, "cw", 14, lambda n, r: contact(n, "tile", r.random() < 0.5, 1) if r.random() < 0.6 else rustle(n, 0.5, 2), 0.8, 900), 0.12))


def bed_oru_wind():
    s = 45
    sand = st(s, "od", 0, 2200, 9000, 1) * db(5.5 * np.clip(slow(s, "ow", 0.13), -2, 2) + 2 * slow(s, "odf", 2.5))[:, None]
    bed("oru_wind", -22, -1, (wind(s, "ow", 38, 6000, -5, 4.2, 0.13, (276, 415)), 1.0), (sand / sand.std(), 0.045), (st(s, "or", -6, 30, 130) * lvl(s, "or", 0.4, 3), 0.45))


def bed_canyon():
    s = 45
    w = wind(s, "cn", 40, 5500, -5, 4.0, 0.1, (96, 131, 178, 237, 349))
    far = fold(reverb(band(w, 90, 900), 5.0, "canyon", 900, 1.0, 0.25), s)
    bed("canyon", -24, -2, (w, 0.8), (far / far.std() * lvl(s, "cf", 0.1, 2.5), 0.5), (distant(s, "cs", 14, lambda n, r: grit(n, [(0, 0.2), (0.2, 1), (r.uniform(0.6, 1.5), 0)], 60, 500, 3000, 0.004), 3.5, 1500), 0.05))


# ---------------------------------------------------------------- placed details


def places():
    s = 9.0
    tt = t(s)
    near = 1 / (1 + ((tt - 4.4) / 1.25) ** 2)                                   # passes at 4.4 s
    m = motor("tram", s, 118, 12, 0.008, 0.4, [(0, 1.05), (3.4, 1.045), (5.4, 0.955), (9, 0.95)], 3200, 0.7)
    rol = norm(band(noise(s, "tramr", -5), 45, 1100) * (1 + 0.4 * slow(s, "tramr", 14)))
    sing = norm(sum(band(noise(s, f"trs{f}"), f * 0.99, f * 1.01, 3) for f in (1240, 1890, 2710))) * np.clip(slow(s, "trs", 0.9), 0, 2)
    r, joints = rng("tram"), []
    for a in np.arange(0.4, 8.4, 0.92):
        joints += [(slam(f"tj{a:.2f}{k}", 74, 0.04, 210, 0.07), a + k * 0.13 + r.uniform(-0.015, 0.015), r.uniform(0.6, 1)) for k in (0, 1)]
    x = (0.35 * m + 0.8 * rol + 0.10 * sing + 0.45 * mix(*joints, loop=s)) * near
    far = band(x, 40, 500)
    x = far * (1 - near) + x * near
    takes("vantry/tram", [room(x * env(s, [(0, 0), (0.8, 1), (8, 1), (9, 0)]), 1.6, "street", 0.2, 2500)], radius=15)
    # a small cab on four lift engines, heard from the seat: a low hum and soft air, nothing high
    s = 12.0
    loop("vantry/taxi", mono(0.75 * hum(s, "taxi", 52, 0.4) + 0.8 * st(s, "taxia", -6, 45, 320, 0.4) * lvl(s, "taxia", 0.15, 1.2) + 0.1 * st(s, "taxib", -5, 320, 1400, 0.4) * lvl(s, "taxib", 0.2, 1.6)), -20, radius=9, gain=-4, q=7)
    takes("vantry/steam", [room(mix((solenoid("vst", 500), 0, 0.3), (air("vst", [(0, 0), (0.05, 1), (0.5, 0.75), (1.6, 0.5), (3.2, 0)], 900, 9000, 0.22), 0.03, 0.7), (air("vst2", [(0, 0), (0.1, 1), (0.8, 0.5), (2.6, 0)], 160, 900, 0.5, -4), 0.03, 0.8),
          (grit("vst", [(0, 0.3), (1.2, 1), (3.0, 0)], 45, 700, 3000, 0.004), 0.4, 0.10)), 1.2, "street", 0.18)], peak=-6, radius=5, gain=-4)
    r, flaps, a = rng("washing"), [], 0.05
    while a < 4.6:
        n, g = f"wf{a:.2f}", r.uniform(0.25, 1)
        flaps += [(burst(n, r.uniform(0.018, 0.045), 110, r.uniform(700, 1700), r.uniform(0.006, 0.02), -4), a, g), (burst(n + "e", 0.010, 700, 4000, 0.004, -2), a + 0.008, 0.16 * g)]
        a += r.uniform(0.07, 0.16) if r.random() < 0.7 else r.uniform(0.25, 0.7)
    cloth = air("wash", [(0, 0), (0.7, 1), (1.6, 0.4), (2.8, 0.9), (4.0, 0.4), (5.2, 0)], 180, 2200, 0.5, -4)
    takes("vantry/washing", [mix(*flaps, (cloth, 0, 0.35), (motor("line", 0.5, 160, 10, 0.08, 0.5, [(0, 1), (0.5, 1.25)], 2500, 0.6) * env(0.5, [(0, 0), (0.2, 1), (0.5, 0)]), 2.5, 0.05))], peak=-8, radius=4, gain=-5)
    sh = []
    for i, (d, up) in enumerate(((1.5, True), (1.25, False)), 1):
        r, k = rng(f"shut{i}"), 30
        at = np.linspace(0, 1, k) ** (0.85 if up else 1.2) * d + r.normal(0, 0.008, k)
        slats = [(metal(f"sh{i}{j}", 330 * r.uniform(0.85, 1.25), 4200, 9, 0.028, 0.9, 0.5), max(0, a), r.uniform(0.35, 1)) for j, a in enumerate(at)]
        roll = norm(band(noise(d, f"shr{i}", -3), 130, 2600) * (1 + 0.6 * slow(d, f"shr{i}", 22))) * env(d, [(0, 0), (0.1, 1), (d - 0.05, 0.9), (d, 0)])
        sh.append(room(mix((solenoid(f"sh{i}", 520), 0, 0.5), *[(x, a + 0.08, 0.4 * g) for x, a, g in slats], (roll, 0.08, 0.4), (slam(f"sh{i}", 85 if up else 66, 0.05, 190, 0.09), d + 0.08, 1 if up else 1.3),
                           (rattle(f"shz{i}", 8, 0.35, 420, 3800, 0.03), d + 0.1, 0.3)), 1.0, "street", 0.15))
    takes("vantry/shutter", sh, radius=6, gain=-2)

    r = rng("tools")
    hang = lambda x, w=0.22: room(x, 2.6, "hangar", w, 2800)
    hammer = mix(*[(mix((metal(f"th{i}", 390 * r.uniform(0.98, 1.02), 5200, 12, 0.13, 1.2, 0.45), 0, 0.8), (thud(f"th{i}", 120, 0.02), 0, 0.6)), a, g) for i, (a, g) in enumerate(((0, 0.7), (0.41, 1), (0.80, 0.9), (1.27, 0.55)))])
    gun = lambda n, d: mix(*[(mix((metal(f"{n}{i}", 620 * r.uniform(0.95, 1.05), 4500, 7, 0.014, 1.2), 0, 0.7), (thud(f"{n}{i}", 150, 0.010), 0, 0.6)), a + r.uniform(-0.003, 0.003) + 0.01, r.uniform(0.7, 1)) for i, a in enumerate(np.arange(0.1, d, 0.043))],
                           (motor(n, d + 0.2, 210, 6, 0.03, 0.7, [(0, 0.5), (0.1, 1.2), (0.25, 1), (d, 0.95), (d + 0.2, 0.4)], 4500) * env(d + 0.2, [(0, 0), (0.05, 1), (d, 0.8), (d + 0.2, 0)]), 0, 0.45))
    e = env(2.2, [(0, 0), (0.2, 0.5), (0.5, 1), (1.5, 0.9), (1.7, 0.4), (2.2, 0)])
    grind = motor("grind", 2.2, 185, 14, 0.02, 0.5, [(0, 0.5), (0.35, 1.15), (0.5, 0.95), (1.5, 0.97), (1.7, 1.1), (2.2, 0.5)], 5000, 0.5) * e + 0.35 * norm(band(noise(2.2, "gr"), 1800, 7500) * (1 + 0.45 * slow(2.2, "gr", 30))) * np.clip(e * 2 - 1, 0, 1)
    drop = mix(*[(metal(f"td{i}", 540 * r.uniform(0.9, 1.15), 4600, 10, 0.045, 1.2, 0.5), a, g) for i, (a, g) in enumerate(((0, 1), (0.13, 0.6), (0.215, 0.45), (0.27, 0.35), (0.305, 0.25), (0.33, 0.2)))])
    takes("hangar/tool", [hang(ratchet("tr", 11, 0.062, 1250)), hang(hammer), hang(mix((gun("tg", 0.55), 0, 1), (gun("th", 0.32), 1.0, 0.9))), hang(grind), hang(drop)], radius=6, gain=-3, drive=2)
    s = 7.5
    e = env(s, [(0, 0), (0.25, 1), (6.2, 0.9), (6.7, 0), (s, 0)])
    c = motor("crane", s, 83, 14, 0.01, 0.4, [(0, 0.3), (0.9, 1), (5.8, 1), (6.7, 0.35), (s, 0.3)], 2600, 0.6)
    rl = norm(band(noise(s, "craner", -5), 45, 800) * (1 + 0.45 * slow(s, "craner", 10)))
    takes("hangar/crane", [hang(mix((solenoid("cr1", 330), 0, 0.5), ((0.35 * c + 0.8 * rl) * e, 0.08, 0.7), (rattle("cr", 16, 6, 300, 2600, 0.05, 1), 0.4, 0.12), (slam("cr", 50, 0.10, 105, 0.2), 6.65, 1), (rattle("crz", 6, 0.7, 300, 2400, 0.06), 6.75, 0.14)), 0.3)], radius=18, gain=-3)
    # two plain struck-bar notes, falling, through a tired horn speaker in a big room
    bar = lambda n, f: norm(modes(2.2, [f, f * 1.004, f * 2.76, f * 5.4], [0.5, 0.42, 0.12, 0.03], [1, 0.6, 0.2, 0.1], n) * np.minimum(1, t(2.2) / 0.006))
    pa = mix((snap("pa", 900, 250), 0, 0.12), (bar("pa1", 440), 0.12, 0.8), (bar("pa2", 349), 0.78, 0.8), (band(noise(3, "pah", -2), 400, 3000) * env(3, [(0, 0), (0.05, 1), (2.6, 1), (3, 0)]), 0.02, 0.012))
    takes("hangar/pa_chime", [hang(band(soft(norm(pa), 2.2), 330, 2600, 3), 0.45)], peak=-8, radius=25, gain=-5, drive=1.0)


GROUPS = {f.__name__: f for f in (bed_hangar, bed_ring_hall, bed_flat, bed_vantry_street, bed_vantry_pad, bed_clinic, bed_oru_wind, bed_canyon,
                                  steps, feet, doors, lifts, use, cargo, ui, radio, places)}


def run(name):
    B.items = {}
    GROUPS[name]()
    return B.items


if __name__ == "__main__":
    want = sys.argv[1:] or list(GROUPS)
    if sys.argv[1:]:
        B.items = json.loads((OUT / "world.json").read_text())
    with Pool(4) as pool:
        for items in pool.imap(run, want, chunksize=1):
            B.items.update(items)
    B.close()
