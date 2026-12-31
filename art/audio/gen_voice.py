"""Tower speech, read straight from data/dialogue/tower.ron so words and sound cannot drift apart.

Voices: Kokoro-82M (Apache 2.0), run on this machine. Set KOKORO to a folder holding
kokoro-v1.0.int8.onnx and voices-v1.0.bin from
github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0 and
`pip install kokoro-onnx numpy scipy`.
"""
import os, re
from math import gcd
import numpy as np
from scipy import signal
from tl_audio import ROOT, SR, Bank, band, noise, soft

PADS, QUEUE = range(0, 21), range(1, 13)
# (voice blend, speed). Hollis: unhurried, every word separate. Yusuf: chatty and quick.
CAST = {"hollis": ({"bm_george": 0.65, "bm_lewis": 0.35}, 0.9), "yusuf": ({"am_puck": 0.6, "am_michael": 0.4}, 1.08)}
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def lines():
    text = (ROOT / "data/dialogue/tower.ron").read_text()
    found = re.findall(r'\(id: "(\w+)", who: "(\w+)", text: "([^"]+)"\)', text)
    assert len(found) == text.count("(id:"), "a tower line did not parse"
    for sid, who, words in found:
        slot = re.search(r"\{(pad|place)\}", words)
        if not slot:
            yield sid, who, words
        else:
            for n in PADS if slot[1] == "pad" else QUEUE:
                yield f"{sid}_{n}", who, words.replace(slot[0], WORDS[n])


def radio(x, name):
    """A good radio: narrow, squeezed, a little grit, faint hiss. Every word must stay clear."""
    x = band(x, 320, 3300, 4)
    level = np.sqrt(signal.sosfiltfilt(signal.butter(1, 12, fs=SR, output="sos"), x ** 2).clip(1e-9))
    x = x / np.maximum(level, 0.12 * level.max()) ** 0.55
    x = soft(x / np.abs(x).max(), 1.8)
    return x + 0.006 * band(noise(len(x) / SR, name), 500, 3200)


if __name__ == "__main__":
    from kokoro_onnx import Kokoro
    folder = os.environ["KOKORO"]
    k = Kokoro(f"{folder}/kokoro-v1.0.int8.onnx", f"{folder}/voices-v1.0.bin")
    bank = Bank("voice")
    for sid, who, words in lines():
        blend, speed = CAST[who]
        style = sum(k.get_voice_style(v) * w for v, w in blend.items())
        x, rate = k.create(words, voice=style, speed=speed, lang="en-gb" if who == "hollis" else "en-us")
        x = np.asarray(x, float)
        loud = np.flatnonzero(np.abs(x) > 0.01 * np.abs(x).max())
        x = x[max(loud[0] - rate // 20, 0): loud[-1] + rate // 8]
        g = gcd(SR, rate)
        bank.save("voice/" + sid, radio(signal.resample_poly(x, SR // g, rate // g), sid),
                  bus="Speech", rms=-20, peak=-2, quality=3)
    bank.close()
