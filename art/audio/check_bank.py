"""Measure every exported sound: python art/audio/check_bank.py [bank ...] [id-filter ...] [--sheet DIR] [--all]

With no bank named it takes all of them. Decodes each file, prints those with a fault and a count of
each kind, and exits 1 if there are any. --all prints every file. --sheet DIR draws spectrograms of
the printed files (12 a sheet).

lufs   loudness as the ear weighs it (BS.1770). Loops, speech and music: gated average.
       Others: loudest 0.4 s.
tp     true peak in dB, between samples too.
end    level of the last 5 ms under the loudest, for sounds that do not loop.
jump   seam roughness / 99.9th percentile roughness elsewhere (second difference).
rep    strongest self-likeness of the level at a lag of 0.12-4 s, and how deep that beat is in dB.
harsh  2-5 kHz against everything, in dB; spike: narrowest peak there over its surroundings.
small  loudness lost on a small speaker that plays nothing under 150 Hz.
sub    energy under 40 Hz against everything, in dB.
click  sharpest lone spike over the 4 ms on both sides of it, in dB.
"""
import json, subprocess, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d, median_filter

SR = 48000
OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "audio"
# Limits, each with its reason.
LIMITS = {
    "peak": -0.5,       # Vorbis overshoots; above this a phone's converter can clip
    "click": 15.0,      # cleanest-to-worst real sounds reach 12; a break in the wave of 0.05 in an engine loop gives 20 or more
    "end": -40.0,       # a cut-off tail 40 dB down is about where a room hides it
    "start": 0.01,      # first or last sample away from zero ticks at -40 dB, unless a hit 20 dB up follows at once
    "jump": 1.5,        # the seam may be as rough as the sound's own roughest moments, not more
    "rep": 0.6,         # with over 1.5 dB of depth, the ear finds the pattern within a few turns
    "harsh loop": -7.0, # a steady sound with a fifth of its energy where the ear is most tender soon tires it
    "harsh": -2.5,      # short sounds may be bright, but not made of it
    "spike": 15.0,      # a line this far out of its surroundings is heard as a whistle
    "ring": 0.3,        # in a short sound such a line is only struck metal, unless it sings on this many seconds
    "dc": 0.003,        # shifts the wave enough to tick when a sound is stopped
    "small": 9.0,       # losing more than this on a laptop turns the sound into another one
    "sub": -4.0,        # over 40% under 40 Hz: headroom spent on what few speakers play
    "silent": -58.0,    # after its playback gain, under the noise of a quiet room at normal volume
    "mono": 4.5,        # loss in dB when a phone adds left and right: 3 is two unrelated ears, more is cancelling
    "balance": 2.0,     # a bed leaning to one side
}
# Takes of one sound must not jump out (3 is plainly louder). Speech is stricter: the player sets one volume for it.
# Beds are wider: a flat at night is meant to be far under a windy pad.
SPREAD = {"takes": 3.0, "step": 6.0, "voice": 2.0, "bed": 12.0, "music": 4.0}
# Meant to be so.
ALLOWED = {
    "alarm/": {"rep", "harsh", "spike"},            # warnings are tones in a rhythm, made to be noticed
    "foot/breath": {"rep"}, "tool/med": {"rep"},    # breath and a pump
    "harrow/": {"rep"}, "finch/": {"rep"},         # a soft throb; an even chord, whose notes meet at a steady beat
    "engine/misfire": {"click"},  # charges that go off late
    "cabin/fire": {"click"},                        # burning things snap
    "body/heart": {"small", "click"}, "body/ring": {"spike", "harsh"},  # felt more than heard; ringing ears are a line
    "law/": {"spike", "click"},                     # a hail through a speaker; two buzzes that stop
    "gun/far": {"small", "click"}, "gun/lever": {"harsh"}, "gun/empty": {"harsh"}, "gun/round_in": {"harsh"},  # a boom far off; small steel parts
    "lock/felt": {"click"},                         # two dull knocks
    "wick/glass": {"spike", "silent"},              # one thin note, only for a silent ship
    "ship/creak": {"click"},                        # metal letting go is a row of small clicks
    "combat/beam": {"click"}, "combat/shield_hit": {"click"},  # electric arcs crackle
    "music/": {"spike"},                            # notes are lines
    "radio/": {"harsh", "click"},                   # a radio is a narrow band, and its relay does click
}


def decode(path):
    ch = int(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels", "-of", "csv=p=0",
                             str(path)], capture_output=True, text=True, check=True).stdout.strip().strip(","))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, ch).astype(float)


def dbs(x):
    return 20 * np.log10(np.maximum(x, 1e-9))


def seam_jump(x):
    """Roughness where the end meets the start, over the 99.9th percentile roughness elsewhere. That counts as at
    least -78 dB of full scale, because a kink below -75 is not heard under any loop here, however smooth the loop."""
    r = np.abs(np.diff(np.vstack([x.reshape(len(x), -1), x[:2].reshape(2, -1)]), 2, axis=0)).max(1)
    return r[-2:].max() / max(np.percentile(r[:-2], 99.9), 1.2e-4)


def level_step(p, win):
    """(change across the seam, 99th percentile of the change at other places), in dB; p is power."""
    n = int(win * SR)
    c = np.concatenate([[0], np.cumsum(np.concatenate([p, p[:2 * n]]))])
    at = np.unique(np.append(np.arange(0, len(p), max(n // 4, 1)), len(p) - n))
    lv = 10 * np.log10((c[at + n] - c[at]) / n + 1e-12), 10 * np.log10((c[at + 2 * n] - c[at + n]) / n + 1e-12)
    d = np.abs(lv[1] - lv[0])
    return d[-1], np.percentile(d[:-1], 99)


@cache
def k_filter():
    shelf = [1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, 0.73248077421585]
    return np.array([shelf, [1, -2, 1, 1, -1.99004745483398, 0.99007225036621]])


def loudness(x, steady):
    p = (signal.sosfilt(k_filter(), np.vstack([x, np.zeros((SR // 2, x.shape[1]))]), axis=0) ** 2).sum(1)
    if x.shape[1] == 1:
        p = p * 2                                       # the game plays mono from both speakers
    if steady:
        p = p[: len(x)]
    n = min(int(0.4 * SR), len(p) - 1)
    c = np.concatenate([[0], np.cumsum(p)])
    w = (c[n:] - c[:-n])[:: SR // 100] / n
    if not steady:
        return -0.691 + 10 * np.log10(w.max() + 1e-12)
    for gate in (1e-7, None):
        w = w[w > (gate if gate else 0.1 * w.mean())] if (w > 1e-7).any() else w
    return -0.691 + 10 * np.log10(w.mean() + 1e-12)


def beat(p):
    """(self-likeness, depth in dB) of the level at short lags, slow swells taken out."""
    n = SR // 50
    e = dbs(np.sqrt(p[: len(p) // n * n].reshape(-1, n).mean(1)) + 1e-5)
    s = np.fft.rfft(e)
    s[np.fft.rfftfreq(len(e), 0.02) < 0.25] = 0
    e = np.fft.irfft(s, len(e))
    a = np.fft.irfft(np.abs(np.fft.rfft(e)) ** 2, len(e))
    near = (a / (a[0] + 1e-9))[6: min(200, len(e) // 2)]
    low = np.flatnonzero(near < 0.3)                    # past the first dip: a slow swell is always like itself just now
    near = near[low[0]:] if len(low) else near[-1:] * 0
    return float(near.max()), float(e.std() * np.sqrt(max(near.max(), 0)) * 2)


def line_lasts(x, hz):
    """Seconds a narrow line stays within 20 dB of its loudest."""
    y = signal.sosfilt(signal.butter(2, [hz * 0.97, hz * 1.03], "band", fs=SR, output="sos"), x.sum(1)) ** 2
    e = y[: len(y) // 240 * 240].reshape(-1, 240).mean(1)
    return (e > e.max() * 0.01).sum() * 240 / SR


def lone_spike(x, floor):
    """Sharpest 0.3 ms of top end over the loudest of the 4 ms before it and after it; and where."""
    hi = np.abs(np.diff(x, 2, axis=0)).max(1)
    hi = maximum_filter1d(hi, 15)[::15]
    m, w = max(1e-4, hi.max() * floor), 13
    if len(hi) < 4 * w:
        return 0.0, 0.0
    side = maximum_filter1d(hi, w)                      # loudest of 13 slots around each point
    g = dbs(hi[w:-w] / np.maximum(np.maximum(side[w - 8: -w - 8], side[w + 8: len(side) - w + 8]), m))
    return float(g.max()), float((g.argmax() + w) * 15 / SR)


def measure(x, sid, it):
    m, bad, loop = {}, [], it["loop"]
    steady = loop or sid.startswith(("voice/", "music/"))
    p = (x ** 2).mean(1)
    m["lufs"] = loudness(x, steady)
    top = [i for i in np.argsort(p)[-200:]]
    m["tp"] = max(dbs(np.abs(signal.resample_poly(x[max(i - 64, 0): i + 64], 4, 1, axis=0)).max()) for i in {j // 64 * 64 + 32 for j in top})
    m["tp"] = max(m["tp"], dbs(np.abs(x).max()))
    m["dc"] = np.abs(x.mean(0)).max()
    clip = np.abs(x).max(1) >= 0.999
    f, s = signal.welch(x, SR, nperseg=min(8192, len(x)), axis=0)
    s = s.sum(1)
    part = lambda a, b: 10 * np.log10(s[(f >= a) & (f < b)].sum() / (s.sum() + 1e-20) + 1e-9)
    m["harsh"], m["sub"] = part(2000, 5000), part(0, 40)
    z, d = (f >= 1500) & (f <= 6500), 10 * np.log10(s + 1e-20)
    over = (d - median_filter(d, 61))[z]
    # a line far under the whole sound is masked by the rest; short sounds hide it sooner
    over[10 * np.log10(maximum_filter1d(s, 3)[z] * 3 / (s.sum() + 1e-20)) < (-30 if steady else -20)] = 0
    m["spike"], m["spike_hz"] = over.max(), f[z][over.argmax()]
    m["small"] = m["lufs"] - loudness(signal.sosfilt(signal.butter(4, 150, "high", fs=SR, output="sos"), x, axis=0), steady)
    m["click"], m["click_at"] = lone_spike(x, 0.01 if steady else 0.03)     # the tail of a short sound hides less
    if loop:
        m["jump"] = seam_jump(x)
        m["steps"] = level_step(p, .05), level_step(p, .4)
        m["rep"], m["depth"] = beat(p)
        if m["jump"] > LIMITS["jump"]: bad.append("seam click")
        # a swell may cross the seam if it is no faster than the sound's own; 3 and 1.5 dB pass unnoticed
        if any(a > max(1.5 * ref, floor) for (a, ref), floor in zip(m["steps"], (3, 1.5))): bad.append("seam level")
        if len(x) < 5.9 * SR: bad.append("short loop")
        if m["rep"] > LIMITS["rep"] and m["depth"] > 1.5: bad.append("rep")
    else:
        n = SR // 200
        e = np.sqrt(np.convolve(p, np.ones(n) / n, "valid"))
        m["end"] = dbs(e[-1] / e.max())
        if m["end"] > LIMITS["end"]: bad.append("end")
        if np.abs(x[0]).max() > max(LIMITS["start"], 0.1 * np.abs(x[:SR // 100]).max()): bad.append("start")
        if np.abs(x[-1]).max() > LIMITS["start"]: bad.append("end")
    if m["tp"] > LIMITS["peak"]: bad.append("peak")
    if (clip[1:] & clip[:-1]).any(): bad.append("clipped")
    if m["click"] > LIMITS["click"]: bad.append("click")
    if m["harsh"] > LIMITS["harsh loop" if steady else "harsh"]: bad.append("harsh")
    if m["spike"] > LIMITS["spike"] and (steady or line_lasts(x, m["spike_hz"]) > LIMITS["ring"]): bad.append("spike")
    if m["dc"] > LIMITS["dc"]: bad.append("dc")
    if m["small"] > LIMITS["small"]: bad.append("small")
    if m["sub"] > LIMITS["sub"]: bad.append("sub")
    if m["lufs"] + it["gain"] < LIMITS["silent"]: bad.append("silent")
    if x.shape[1] == 2:
        if it["radius"]: bad.append("placed but stereo")
        if 10 * np.log10(p.mean() / ((x.mean(1) ** 2).mean() + 1e-12)) > LIMITS["mono"]: bad.append("mono")
        if abs(np.diff(dbs(np.sqrt((x ** 2).mean(0)))))[0] > LIMITS["balance"]: bad.append("balance")
    ok = set().union(*(v for k, v in ALLOWED.items() if sid.startswith(k)))
    return m, [b for b in bad if b not in ok]


def check(job):
    sid, fn, it = job
    try:
        x = decode(OUT / fn)
        assert len(x) > 100 and np.isfinite(x).all()
    except (subprocess.CalledProcessError, ValueError, AssertionError):
        return sid, fn, it, None, ["missing or broken"]
    m, bad = measure(x, sid, it)
    m["sec"] = len(x) / SR
    return sid, fn, it, m, bad


def compare(rows):
    """Loudness against the others of its group."""
    groups = defaultdict(list)
    for row in rows:
        sid, folder = row[0], row[0].split("/")[0]
        if row[3] is None: continue
        if len(row[2]["files"]) > 1: groups["takes", sid].append(row)
        if folder in SPREAD: groups[folder, sid.rsplit("_", 1)[-1] if folder == "step" else row[2]["bus"]].append(row)
    for (kind, _), rs in groups.items():
        heard = [r[3]["lufs"] + r[2]["gain"] for r in rs]
        for r, h in zip(rs, heard):
            if abs(h - np.median(heard)) > SPREAD[kind]:
                r[4].append(f"{h - np.median(heard):+.0f} dB in {kind}")


def line(row):
    _, fn, it, m, bad = row
    if m is None:
        return f"{fn:30} FAULT: {', '.join(bad)}"
    s = (f"{fn[:-4]:30}{m['sec']:6.1f}{m['lufs']:7.1f}{m['tp']:7.1f}{m['harsh']:7.1f}{m['spike']:5.0f}@{m['spike_hz']:<5.0f}{m['small']:5.1f}{m['sub']:6.1f}"
         f"{m['click']:6.0f}@{m['click_at']:<6.2f}")
    s += f"{m['jump']:5.2f} {m['rep']:5.2f}/{m['depth']:<4.1f}" if it["loop"] else f"{m['end']:5.0f}{'':11}"
    return s + (f"  FAULT: {', '.join(bad)}" if bad else "")


def sheet(items, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = -(-len(items) // 3)
    fig, ax = plt.subplots(rows, 3, figsize=(20, 3.6 * rows), squeeze=False)
    for a in ax.flat[len(items):]: a.axis("off")
    for a, name in zip(ax.flat, items):
        x = decode(OUT / f"{name}.ogg")
        f, tt, s = signal.spectrogram(x.mean(1), SR, nperseg=2048, noverlap=1536)
        n = len(tt) // 500 + 1                          # no more columns than the picture can show
        tt, s = tt[::n], s[:, ::n]
        a.pcolormesh(tt, f[1:], 10 * np.log10(s[1:] + 1e-14), vmin=-110, vmax=-40, cmap="magma", rasterized=True)
        a.set_yscale("log"); a.set_ylim(30, 20000); a.set_title(name)
    fig.tight_layout(); fig.savefig(path, dpi=60); plt.close(fig)


def main(args):
    sheets = Path(args.pop(args.index("--sheet") + 1)) if "--sheet" in args else None
    show_all = "--all" in args
    args = [a for a in args if not a.startswith("--")]
    banks = {f.stem: json.loads(f.read_text()) for f in sorted(OUT.glob("*.json"))}
    named = [a for a in args if a in banks]
    only = [a for a in args if a not in banks]
    known = Counter(sid for b in banks.values() for sid in b)
    stray = {str(f.relative_to(OUT)) for f in OUT.rglob("*.ogg")} - {f for b in banks.values() for it in b.values() for f in it["files"]}
    jobs = [(sid, fn, it) for b in named or banks for sid, it in sorted(banks[b].items()) for fn in it["files"]
            if not only or any(a in sid for a in only)]
    if not jobs: sys.exit(__doc__)
    with ProcessPoolExecutor(4) as pool:                # up to 0.5 GB each for the music
        rows = list(pool.map(check, jobs, chunksize=4))
    compare(rows)
    shown = [r for r in rows if r[4] or show_all]
    print(f"{'file':30}{'sec':>6}{'lufs':>7}{'tp':>7}{'harsh':>7}{'spike':>7}{'small':>9}{'sub':>6}{'click':>8}    jump/end  rep")
    for r in shown: print(line(r))
    for fn in sorted(stray): print(f"{fn:30} FAULT: in no list")
    twice = [sid for sid, n in known.items() if n > 1]
    for sid in twice: print(f"{sid:30} FAULT: in two lists")
    if sheets:
        sheets.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(shown), 12):
            sheet([r[1][:-4] for r in shown[i:i + 12]], sheets / f"sheet_{i // 12 + 1}.png")
    kinds = Counter(b.split("dB in")[-1].strip() if "dB in" in b else b for r in rows for b in r[4])
    faulty = sum(bool(r[4]) for r in rows) + len(stray) + len(twice)
    print(f"{len(rows)} files, {sum((OUT / r[1]).stat().st_size for r in rows if r[3]) / 1e6:.1f} MB, {faulty} faulty  {dict(kinds)}")
    return 1 if faulty else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
