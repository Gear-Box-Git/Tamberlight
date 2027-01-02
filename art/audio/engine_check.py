"""Can the makers be told apart by ear, whatever the size of the ship? Mixes the engines of all 22 ships as
ship_sound.gd does, for each way they are heard, and lets a simple listener name the maker of each ship from the
other ships alone. It judges what an ear would: the colour of the sound and its rhythm, never its loudness.

Run: python engine_check.py [--wav DIR]      exits 1 if any ship is taken for another maker's
"""
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from scipy import signal
from check_bank import decode
from tl_audio import OUT, SR

SHIPS = {
    "dray": {"wren": 14, "tern": 40, "gannet": 120}, "harrow": {"pick": 12, "drudge": 37, "slow_lorry": 205},
    "ostrell": {"stoat": 17, "stoat_crew": 24, "mastiff": 34, "patience": 300}, "reef": {"fry": 17, "conger": 30, "shoal": 140},
    "finch": {"linnet": 15, "evensong": 43, "nocturne": 180}, "volt": {"arc_44": 19, "relay": 30, "meridian": 90},
    "patch": {"stray": 10, "magpie": 35, "commons": 160},
}
# What is heard: the layer, how it is re-pitched by throttle, and the highest note that reaches the ear, in Hz.
WAYS = {
    "inside, idle": ("engine_idle", 0.96, 18000), "inside, half": ("engine_mid", 1.0, 18000), "inside, full": ("engine_full", 1.0, 18000),
    "inside, lift engines": ("lift_loop", 1.0, 18000), "outside, near": ("engine_out_near", 1.05, 9000),
    "outside, thin air": ("engine_out_near", 1.05, 3000), "outside, far": ("engine_out_far", 1.05, 9000), "outside, lift engines": ("lift_out", 1.0, 9000),
}


def deep(length):
    return float(np.clip((length / 40) ** -0.15, 0.74, 1.24))


def heard(maker, length, way):
    layer, pitch, cut = WAYS[way]
    x = decode(OUT / maker / f"{layer}.ogg")
    x = x.mean(1) if x.ndim == 2 else x
    n = int(len(x) / (deep(length) * pitch))
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    x = signal.sosfilt(signal.butter(1, min(cut, 0.45 * SR), output="sos", fs=SR), x)
    return x / x.std()


# The most edge a sound may have, outside and aboard, and the most flutter, in percent.
EDGE = (40, 1)
FLUTTER = 42
EDGES = np.geomspace(45, 9000, 25)


def ear(x):
    """Colour: how the sound is spread over 24 bands. Tone: how much lines stand out. Rhythm: how strongly three
    parts of it beat, at 0.2 to 60 times a second."""
    f, p = signal.welch(x, SR, nperseg=16384)
    bands = np.array([p[(f >= a) & (f < b)].sum() for a, b in zip(EDGES, EDGES[1:])])
    colour = 10 * np.log10(bands / bands.sum() + 1e-5)
    tone = [10 * np.log10(p[q].max() / np.median(p[q])) for q in ((f > 45) & (f < 200), (f > 200) & (f < 700), (f > 700) & (f < 3000))]
    rhythm = []
    for lo, hi in ((45, 250), (250, 1000), (1000, 5000)):
        e = np.abs(signal.hilbert(signal.sosfilt(signal.butter(3, (lo, hi), "band", output="sos", fs=SR), x)))
        e = signal.resample_poly(e, 1, 200)
        g, m = signal.welch(e / e.mean() - 1, SR / 200, nperseg=min(len(e), 1024))
        rhythm += [10 * np.log10(m[(g >= a) & (g < b)].sum() * (g[1] - g[0]) + 1e-4) for a, b in ((.2, 1), (1, 3), (3, 7), (7, 14), (14, 28), (28, 60))]
    return np.concatenate([colour * 0.6, np.array(tone), np.array(rhythm)])


def harsh(x):
    """What grates, as an ear weighs it. Edge: percent of the loudness that lies above 1 kHz. Flutter: how deeply each
    band of the ear shakes 20 to 150 times a second, which is heard as rough and never as a beat."""
    f, p = signal.welch(x, SR, nperseg=16384)
    q = f ** 2
    p = p * (12194 ** 2 * q ** 2 / ((q + 20.6 ** 2) * np.sqrt((q + 107.7 ** 2) * (q + 737.9 ** 2)) * (q + 12194 ** 2))) ** 2
    mids, total = np.geomspace(60, 6000, 24), 0.0
    for mid in mids:
        half = max(12.35 * (1 + mid * 0.00437), 25)                  # half as wide as a band of the ear
        band = signal.sosfiltfilt(signal.butter(2, (max(mid - half, 20), mid + half), "band", output="sos", fs=SR), x)
        e = signal.resample_poly(np.abs(signal.hilbert(band)), 1, 100)
        g, m = signal.welch(e / e.mean() - 1, SR / 100, nperseg=1024)
        share = p[(f >= mid * 0.905) & (f < mid * 1.105)].sum() / p.sum()
        total += share * np.sqrt(m[(g >= 20) & (g < 150)].sum() * g[1])
    return 100 * p[f > 1000].sum() / p.sum(), 100 * total


def one(maker, length, way):
    return ear(heard(maker, length, way))


def rough(maker, way):
    return harsh(heard(maker, 40, way))


def main():
    with Pool() as pool:
        measure(pool)


def measure(pool):
    wrong, worst = 0, {}
    print("edge and flutter, %      " + "".join(f"{m:>12}" for m in SHIPS))
    for way in WAYS:
        row = pool.starmap(rough, [(m, way) for m in SHIPS])
        wrong += sum(edge > EDGE[way[:6] == "inside"] or flutter > FLUTTER for edge, flutter in row)
        print(f"{way:25}" + "".join(f"{e:7.1f}{r:5.0f}" for e, r in row))
    bad = wrong
    for way in WAYS:
        ships = [(m, s, l) for m, all in SHIPS.items() for s, l in all.items()]
        got = dict(zip([x[:2] for x in ships], pool.starmap(one, [(m, l, way) for m, _, l in ships], chunksize=1)))
        for (m, s), v in got.items():
            # Told from the other ships of each maker, never from itself.
            near = {k: min(np.sqrt(((v - w) ** 2).mean()) for (n, r), w in got.items() if n == k and r != s) for k in SHIPS}
            other = min((d, k) for k, d in near.items() if k != m)
            ratio = other[0] / near[m]
            if ratio < worst.get(way, (9e9,))[0]: worst[way] = (ratio, s, m, other[1])
            if ratio <= 1:
                wrong += 1
                print(f"{way:24} {s} ({m}) is taken for {other[1]}: {near[m]:.1f} dB from its own, {other[0]:.1f} from that")
    for way, (ratio, s, m, k) in worst.items():
        print(f"{way:24} closest call {s:10} ({m}) with {k:8} {ratio:.2f}")
    n = len(WAYS) * sum(len(a) for a in SHIPS.values())
    print(f"{n - wrong + bad} of {n} named right, {bad} too harsh")
    if "--wav" in sys.argv:
        from scipy.io import wavfile
        folder = Path(sys.argv[sys.argv.index("--wav") + 1]); folder.mkdir(parents=True, exist_ok=True)
        for way in WAYS:
            row = [heard(m, l, way)[:4 * SR] * 0.1 for m, all in SHIPS.items() for l in list(all.values())[1:2]]
            wavfile.write(folder / f"{way.replace(', ', '_').replace(' ', '_')}.wav", SR, (np.concatenate(row).clip(-1, 1) * 32767).astype(np.int16))
    sys.exit(wrong > 0)


if __name__ == "__main__":
    main()
