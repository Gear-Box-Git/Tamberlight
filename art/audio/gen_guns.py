"""Bank `guns`: guns with powder in them, and hands working them. Real recordings, all CC0: see source/guns/README.md.

Run: python art/audio/gen_guns.py

The beam, rail and torch are nothing anyone has recorded, and stay in gen_fight.py.
"""
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
from tl_audio import SR, Bank, band, soft

HERE = Path(__file__).parent / "source" / "guns"
B = Bank("guns")
# kind: seconds kept, pitch, how hard the blast is leaned on (a bare recording is one spike, and sounds thin), bass added (dB under 160 Hz), gain
SHOTS = {
    "pistol": (0.9, 1.0, 5.7, 3, -4.0), "revolver": (1.1, 0.94, 6.2, 4, -4.0), "short": (0.75, 1.04, 5.7, 3, -4.0),
    "rifle": (1.0, 1.0, 6.8, 4, -4.0), "lever_rifle": (1.4, 0.97, 6.8, 4, -4.0), "support": (1.0, 0.88, 7.3, 5, -4.0),
    "long": (2.1, 0.93, 7.8, 5, -4.0), "shotgun": (1.6, 0.95, 7.3, 5, -4.0),
}
# kind: gain, pitch, dB over 2.5 kHz
HANDS = {
    "pistol_out": (-5.0, 1, 0), "pistol_in": (-3.0, 1, 0), "slide": (-4.0, 1, 0), "mag_out": (-7.0, 1, 0), "mag_in": (-8.0, 1, 0),
    "bolt": (-10.0, 1, 0), "turnbolt": (-10.0, 1, 0), "pump": (-9.0, 1, 0), "work_lever": (-5.0, 1, 0), "shell_in": (-3.0, 1, 0),
    "round_in": (-3.0, 1, -4), "open": (-2.0, 1, 0), "close": (0.0, 0.94, -6), "empty": (-4.0, 1, 0), "jam": (-5.0, 1, 0),
}
# The game asks for these as the magazine seats or the slide slams, so that must come this soon after the start, seconds.
LEAD = {"pistol_in": 0.07, "mag_in": 0.07, "slide": 0.17, "bolt": 0.16, "shell_in": 0.08, "round_in": 0.08, "close": 0.06}
FROM = {"mag_out": "rifle_out", "mag_in": "rifle_in"}


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").astype(float)


def pitched(x, by):
    return x if by == 1 else signal.resample(x, int(len(x) / by))


def clean(x, lo, hi=None):
    """The filters are circular, so silence stands between the end and the start."""
    n = len(x)
    return band(np.concatenate([x, np.zeros(SR // 4)]), lo, hi)[:n]


def fade(x, secs, part=0.6):
    """Kept whole at first, then let go, so that fast fire does not pile tail on tail."""
    x = x[: int(secs * SR)].copy()
    n = int(len(x) * part)
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def shot(x, secs, pitch, drive, bass):
    x = clean(pitched(x, pitch), 38)
    x = x + (10 ** (bass / 20) - 1) * clean(x, 38, 160)
    return fade(soft(x / np.abs(x).max(), drive), secs)


def hands(x, pitch, top):
    x = clean(pitched(x, pitch), 70)
    return x + (10 ** (top / 20) - 1) * clean(x, 2500)


def led(x, lead):
    return x if lead is None else x[max(0, int(np.argmax(np.abs(x))) - int(lead * SR)):]


def takes(kind):
    return sorted(HERE.glob(kind + ".*.ogg"), key=lambda p: int(p.name.split(".")[1]))


def save(sid, made, peak=-2.5, **how):
    for i, x in enumerate(made, 1):
        B.save(f"{sid}.{i}", x, bus="World", peak=peak, **how)


if __name__ == "__main__":
    for kind, (secs, pitch, drive, bass, gain) in SHOTS.items():
        save("gun/" + kind, [shot(read(p), secs, pitch, drive, bass) for p in takes(kind)], peak=-3.2, radius=7, gain=gain + 0.7)
    # A shotgun an octave down with its crack gone is the thump of a grenade leaving.
    save("gun/launcher", [fade(clean(shot(read(p), 1.6, 0.55, 6.0, 5), 38, 1500), 1.1) for p in takes("launcher")], radius=6, gain=-4.0)
    save("gun/far", [fade(clean(soft(read(p), 5.0), 40, 1100), 3.2, 0.7) for p in takes("far")], radius=30, gain=-9.5)
    for kind, (gain, pitch, top) in HANDS.items():
        save("gun/" + kind, [led(hands(read(p), pitch, top), LEAD.get(kind)) for p in takes(FROM.get(kind, kind))], peak=-3.6, radius=2, gain=gain + 1.1)
    B.close()
