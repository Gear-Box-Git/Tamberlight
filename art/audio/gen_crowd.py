"""A crowd to sit far back in place sounds: eight licensed synthetic voices, each heard twice at
different times and places, talking over each other. Writes art/audio/source/crowd.ogg, which
gen_world.py blurs until no word can be made out. Needs KOKORO, as gen_voice.py does."""
import os, re
import numpy as np
from scipy import signal
from tl_audio import ROOT, SR, rng
import subprocess

SECS = 50
CAST = ["af_heart", "am_michael", "bf_emma", "bm_lewis", "am_fenrir", "af_nicole", "bm_daniel", "bf_isabella"]

if __name__ == "__main__":
    from kokoro_onnx import Kokoro
    k = Kokoro(os.environ["KOKORO"] + "/kokoro-v1.0.int8.onnx", os.environ["KOKORO"] + "/voices-v1.0.bin")
    said = [s for f in sorted((ROOT / "data/characters").glob("*.ron")) for s in re.findall(r'text: "([^"]+)"', f.read_text())]
    r = rng("crowd")
    r.shuffle(said)
    out = np.zeros((SECS * SR, 2))
    for i, voice in enumerate(CAST):
        at, one = 0.0, np.zeros(SECS * SR)
        while at < SECS * 0.55:                  # talk, then listen
            x, rate = k.create(said.pop(), voice=voice, speed=r.uniform(0.95, 1.2), lang="en-us" if voice[0] == "a" else "en-gb")
            x = signal.resample_poly(x, SR, rate)
            n = int(at * SR)
            m = min(len(x), len(one) - n)
            one[n:n + m] += x[:m]
            at += len(x) / SR + r.uniform(0.4, 2.5)
        one /= one[one != 0].std()
        for copy in range(2):
            y = np.roll(one, int((copy * SECS / 2 + r.uniform(0, 6)) * SR)) * r.lognormal(0, 0.3)
            a = r.uniform(0.1, 1.45)
            out += np.stack([y * np.cos(a), y * np.sin(a)], 1)
    out *= 0.7 / np.abs(out).max()
    path = ROOT / "art/audio/source/crowd.ogg"
    path.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-map_metadata", "-1",
                    "-fflags", "+bitexact", "-flags:a", "+bitexact", "-serial_offset", "1", "-c:a", "libvorbis", "-q:a", "3", str(path)],
                   input=out.astype("<f4").tobytes(), check=True)
