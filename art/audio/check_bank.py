"""Measure an exported sound bank: python art/audio/check_bank.py ship [--sheet DIR] [id-filter ...]

Decodes every file in <bank>.json and prints level, peak, spectrum and, for loops, how the seam
compares with the rest of the sound. Exits 1 if anything is faulty. --sheet DIR also writes
spectrograms there (about 12 files a sheet).

jump   seam roughness / 99.9th percentile roughness elsewhere (second difference). Over 1.5 faults.
step   level change across the seam in dB, and the 99th percentile of such changes elsewhere,
       in 50 ms and 400 ms windows. Faults when well above what the sound does anyway.
rep    strongest self-similarity of the level envelope at a lag of 0.5 s or more: high means an audible
       pattern. Information only, since alarms and motors are meant to have one.
bands  dB relative to the whole: <80, 80-300, 300-2k, 2k-8k, >8k Hz.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

SR = 48000
OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "audio"
EDGES = [0, 80, 300, 2000, 8000, SR / 2]


def decode(path):
    ch = int(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels", "-of", "csv=p=0",
                             str(path)], capture_output=True, text=True, check=True).stdout.strip().strip(","))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, ch).astype(float)


def dbs(x):
    return 20 * np.log10(np.maximum(x, 1e-9))


def seam_jump(x):
    """Roughness where the end meets the start, over the 99.9th percentile roughness elsewhere."""
    r = np.abs(np.diff(np.vstack([x, x[:2]]), 2, axis=0)).max(1)
    return r[-2:].max() / (np.percentile(r[:-2], 99.9) + 1e-9)


def level_step(p, win):
    """(change across the seam, 99th percentile of the change at other places), in dB; p is power."""
    n = int(win * SR)
    c = np.concatenate([[0], np.cumsum(np.concatenate([p, p[:2 * n]]))])
    at = np.unique(np.append(np.arange(0, len(p), max(n // 4, 1)), len(p) - n))
    lv = 10 * np.log10((c[at + n] - c[at]) / n + 1e-12), 10 * np.log10((c[at + 2 * n] - c[at + n]) / n + 1e-12)
    d = np.abs(lv[1] - lv[0])
    return d[-1], np.percentile(d[:-1], 99)


def envelope_repeat(p):
    n = SR // 50
    e = dbs(np.sqrt(p[: len(p) // n * n].reshape(-1, n).mean(1)) + 1e-5)
    e -= e.mean()
    if e.std() < 0.05 or len(e) < 100:
        return 0.0
    a = np.fft.irfft(np.abs(np.fft.rfft(e)) ** 2, len(e))
    return float((a / a[0])[25: len(e) // 2].max())


def measure(x, loop):
    m, bad = {}, []
    p = (x ** 2).mean(1)
    m["rms"], m["peak"], m["dc"] = dbs(np.sqrt(p.mean())), dbs(np.abs(x).max()), np.abs(x.mean(0)).max()
    clip = np.abs(x).max(1) >= 0.999
    m["clip"] = int((clip[1:] & clip[:-1]).sum())
    spec = sum(np.abs(np.fft.rfft(x[:, c])) ** 2 for c in range(x.shape[1]))
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m["cent"] = (f * spec).sum() / (spec.sum() + 1e-20)
    m["bands"] = [10 * np.log10(spec[(f >= a) & (f < b)].sum() / (spec.sum() + 1e-20) + 1e-9)
                  for a, b in zip(EDGES, EDGES[1:])]
    if m["rms"] < -55 or m["peak"] < -40: bad.append("silent")
    if m["peak"] > -0.5: bad.append("peak")
    if m["clip"]: bad.append("clipped")
    if m["dc"] > 0.003: bad.append("dc")
    if loop:
        m["jump"] = seam_jump(x)
        m["s50"], m["s400"] = level_step(p, .05), level_step(p, .4)
        m["rep"] = envelope_repeat(p)
        if m["jump"] > 1.5: bad.append("seam click")
        if any(s > max(1.5 * ref, floor) for (s, ref), floor in ((m["s50"], 3), (m["s400"], 1.5))):
            bad.append("seam level")
        if len(x) < 5.9 * SR: bad.append("short loop")
    return m, bad


def sheet(items, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.signal import spectrogram
    rows = -(-len(items) // 3)
    fig, ax = plt.subplots(rows, 3, figsize=(20, 3.6 * rows), squeeze=False)
    for a in ax.flat[len(items):]: a.axis("off")
    for a, (name, x) in zip(ax.flat, items):
        f, tt, s = spectrogram(x.mean(1), SR, nperseg=2048, noverlap=1536)
        d = 10 * np.log10(s + 1e-14)
        a.pcolormesh(tt, f[1:], d[1:], vmin=-110, vmax=-40, cmap="magma", rasterized=True)
        a.set_yscale("log"); a.set_ylim(30, 20000); a.set_title(name)
    fig.tight_layout(); fig.savefig(path, dpi=60); plt.close(fig)


def main(args):
    sheets = Path(args.pop(args.index("--sheet") + 1)) if "--sheet" in args else None
    args = [a for a in args if a != "--sheet"]
    if not args: sys.exit(__doc__)
    index = OUT / f"{args[0]}.json"
    if not index.exists(): sys.exit(f"missing {index}")
    faults, size, shown = 0, 0, []
    print(f"{'file':28}{'sec':>6}{'rms':>7}{'peak':>7}{'cent':>7}{'dc':>8}  <80 -300  -2k  -8k  >8k   jump  step50/ref  step400/ref  rep")
    for sid, it in sorted(json.loads(index.read_text()).items()):
        if args[1:] and not any(a in sid for a in args[1:]): continue
        for fn in it["files"]:
            path = OUT / fn
            if not path.exists() or not path.stat().st_size:
                print(f"{fn:28} FAULT: missing"); faults += 1; continue
            size += path.stat().st_size
            try:
                x = decode(path)
            except subprocess.CalledProcessError:
                x = np.zeros((0, 1))
            if len(x) < 100 or not np.isfinite(x).all():
                print(f"{fn:28} FAULT: undecodable or empty"); faults += 1; continue
            m, bad = measure(x, it["loop"])
            line = (f"{fn[:-4]:28}{len(x) / SR:6.2f}{m['rms']:7.1f}{m['peak']:7.1f}{m['cent']:7.0f}{m['dc']:8.4f}"
                    + "".join(f"{max(b, -99):5.0f}" for b in m["bands"]))
            if it["loop"]:
                line += (f"{m['jump']:7.2f}  {m['s50'][0]:4.1f}/{m['s50'][1]:4.1f}    {m['s400'][0]:4.1f}/{m['s400'][1]:4.1f}"
                         f"   {m['rep']:5.2f}")
            print(line + (f"  FAULT: {', '.join(bad)}" if bad else ""))
            faults += bool(bad)
            if sheets: shown.append((fn[:-4], x))
    if sheets:
        sheets.mkdir(parents=True, exist_ok=True)
        for i in range(0, len(shown), 12):
            sheet(shown[i:i + 12], sheets / f"{args[0]}_{i // 12 + 1}.png")
    print(f"{size / 1e6:.2f} MB, {faults} faulty")
    return 1 if faults or not size else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
