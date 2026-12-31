"""Shared helpers for every sound generator: seeded noise, filters, seamless loops, export.

Mono or stereo float arrays, 48 kHz. Stereo is shape (n, 2). `Bank.save` writes an .ogg under
client/assets/audio and records it in <bank>.json there, which the client reads.
"""
import json, subprocess, zlib
from pathlib import Path
import numpy as np
from scipy import signal

SR = 48000
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "client" / "assets" / "audio"
BUSES = {"Ship", "Outside", "World", "Foot", "Speech", "UI", "Music"}


def rng(name):
    """Same name, same noise, on every machine."""
    return np.random.default_rng(zlib.crc32(name.encode()))


def t(seconds):
    return np.arange(int(round(seconds * SR))) / SR


def db(x):
    return 10 ** (x / 20)


def noise(seconds, name, tilt=0.0):
    """Gaussian noise with a spectral slope in dB per octave (0 white, -3 pink, -6 brown).
    Made in the frequency domain, so it is periodic: it loops with no seam."""
    n = int(round(seconds * SR))
    spec = np.fft.rfft(rng(name).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    gain = np.zeros_like(f)
    gain[f >= 15] = (f[f >= 15] / 1000) ** (tilt / 6.0206)
    x = np.fft.irfft(spec * gain, n)
    return x / (np.std(x) + 1e-12)


def band(x, lo=None, hi=None, order=2):
    """Zero-phase circular filter (Butterworth magnitude). Keeps loops seamless."""
    n = x.shape[0]
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if x.ndim == 2:
        g = g[:, None]
    return np.fft.irfft(np.fft.rfft(x, axis=0) * g, n, axis=0)


def resonate(x, freq, q, gain=1.0):
    """Causal resonator, for struck metal and nozzles. Not loop safe on its own; use loop_xfade."""
    b, a = signal.iirpeak(freq, q, SR)
    return signal.lfilter(b, a, x, axis=0) * gain


def modes(seconds, freqs, decays, amps, name="modes"):
    """Sum of decaying sines: the ring of a struck object."""
    tt = t(seconds)
    ph = rng(name).uniform(0, 2 * np.pi, len(freqs))
    return sum(a * np.exp(-tt / d) * np.sin(2 * np.pi * f * tt + p)
               for f, d, a, p in zip(freqs, decays, amps, ph))


def env(seconds, points):
    """Straight-line envelope from [(time, level), ...]."""
    ts, vs = zip(*points)
    return np.interp(t(seconds), ts, vs)


def loop_xfade(x, fade=0.5):
    """Turn a longer take into a seamless loop by folding its tail over its head (equal power)."""
    n = int(fade * SR)
    w = np.linspace(0, np.pi / 2, n)
    fin, fout = np.sin(w), np.cos(w)
    if x.ndim == 2:
        fin, fout = fin[:, None], fout[:, None]
    y = x[:-n].copy()
    y[:n] = x[:n] * fin + x[-n:] * fout
    return y


def reverb(x, secs, name, bright=4000, wet=0.3, pre=0.01):
    """A made-up room. Mono in gives stereo out. The filter's wrapped pre-ring is cut from the end:
    left in, it plays every sound a second time after the tail."""
    n = int(secs * 1.3 * SR)
    ir = np.vstack([rng("rev" + name).standard_normal((n, 2)) * np.exp(-6.9 * np.arange(n) / (secs * SR))[:, None], np.zeros((SR, 2))])
    ir = np.vstack([np.zeros((int(pre * SR), 2)), band(ir, 80, bright, 1)[:n] * np.minimum(1, np.arange(n, 0, -1) / (0.1 * n))[:, None]])
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    s = x if x.ndim == 2 else np.stack([x, x], 1)
    y = np.stack([signal.fftconvolve(s[:, c], ir[:, c]) for c in (0, 1)], 1) * wet
    y[:len(s)] += s * (1 - wet)
    return y


def soft(x, drive=1.0):
    return np.tanh(x * drive) / np.tanh(drive)


class Bank:
    """One generator, one bank, one json file."""

    def __init__(self, name):
        self.name, self.items = name, {}

    def save(self, sid, x, *, bus, loop=False, rms=None, peak=-1.0, gain=0.0, radius=0.0,
             caption=None, quality=5):
        """sid: 'folder/name', or 'folder/name.3' for take 3 of a sound with variations.
        rms: loudness in dBFS (loops), limited by peak. Otherwise peak-normalised.
        gain: extra dB at playback. radius: metres at which it is about full level; 0 = not placed.
        caption: key for subtitles, only for sounds that tell the player something."""
        assert bus in BUSES, bus
        x = np.asarray(x, float)
        assert np.isfinite(x).all(), sid
        x = x - x.mean(axis=0)
        if not loop:                      # no clicks at either end
            n = min(96, len(x) // 4)
            e = np.ones(len(x)); e[:n] = np.linspace(0, 1, n)
            m = min(int(0.02 * SR), len(x) // 4); e[-m:] *= np.linspace(1, 0, m)
            x = x * (e[:, None] if x.ndim == 2 else e)
        g = db(peak) / (np.abs(x).max() + 1e-12)
        if rms is not None:
            g = min(g, db(rms) / (np.sqrt((x ** 2).mean()) + 1e-12))
        x = (x * g).astype("<f4")
        path = OUT / (sid + ".ogg")
        path.parent.mkdir(parents=True, exist_ok=True)
        ch = 1 if x.ndim == 1 else 2
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(ch),
                        "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                        "-serial_offset", "1", "-c:a", "libvorbis", "-q:a", str(quality), str(path)],
                       input=x.tobytes(), check=True)
        base, _, take = sid.rpartition(".") if sid.rsplit(".", 1)[-1].isdigit() else (sid, "", "")
        it = self.items.setdefault(base, {"files": [], "bus": bus, "loop": loop, "gain": gain,
                                          "radius": radius, "seconds": round(len(x) / SR, 3)})
        it["files"].append(sid + ".ogg")
        if caption:
            it["caption"] = caption
        return x

    def close(self):
        path = OUT / f"{self.name}.json"
        path.write_text(json.dumps(self.items, indent=1, sort_keys=True) + "\n")
        print(self.name, len(self.items), "sounds,", sum(len(i["files"]) for i in self.items.values()), "files")
