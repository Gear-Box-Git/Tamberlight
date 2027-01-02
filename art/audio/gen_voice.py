"""Everything spoken over the radio, read straight from data/dialogue so words and sound cannot drift apart.

Run: python gen_voice.py       every line and voice.json
     python gen_voice.py fd_   only lines whose id starts so, the others left as they are

Voices: Kokoro-82M (Apache 2.0), run on this machine. Set KOKORO to a folder holding
kokoro-v1.0.int8.onnx and voices-v1.0.bin from
github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0 and
`pip install kokoro-onnx numpy scipy`.
"""
import json, os, re, sys
from math import gcd
import numpy as np
from scipy import signal
from tl_audio import OUT, ROOT, SR, Bank, band, noise, soft

PADS, QUEUE = {"corrin": range(1, 27), "vantry": range(1, 23), "port": range(1, 13)}, range(1, 13)  # spoken as painted, from 1. The game counts pads from 0 and adds one
# (voice blend, speed). Hollis: unhurried, every word separate. Yusuf: chatty and quick.
# Rosa: low, dry and brisk. Port: the towers of all other stations, friendly and even.
CAST = {"port": ({"af_heart": 0.6, "bf_emma": 0.4}, 1.0), "hollis": ({"bm_george": 0.65, "bm_lewis": 0.35}, 0.9), "yusuf": ({"am_puck": 0.6, "am_michael": 0.4}, 1.08),
        "rosa": ({"af_alloy": 0.6, "af_kore": 0.4}, 0.98)}
# Words the model reads the wrong way: here "close" is something you do.
SAY = {"klˈoʊs ðə": "klˈoʊz ðə"}
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
WORDS += [f"twenty-{n}" for n in WORDS[1:7]]


def lines():
    text = "".join(f.read_text() for f in sorted((ROOT / "data/dialogue").glob("*.ron")))
    found = re.findall(r'\(id: "(\w+)", who: "(\w+)", text: "([^"]+)"\)', text)
    assert len(found) == text.count("(id:"), "a line did not parse"
    for sid, who, words in found:
        slot = re.search(r"\{(pad|place)\}", words)
        if not slot:
            yield sid, who, words
        else:
            for n in PADS[sid.split("_")[1]] if slot[1] == "pad" else QUEUE:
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
    want, index = tuple(sys.argv[1:]), OUT / "voice.json"
    if want:
        bank.items = json.loads(index.read_text())
    for sid, who, words in lines():
        if want and not sid.startswith(want):
            continue
        bank.items.pop("voice/" + sid, None)
        blend, speed = CAST[who]
        style = sum(k.get_voice_style(v) * w for v, w in blend.items())
        sounds = k.tokenizer.phonemize(words, "en-gb" if who == "hollis" else "en-us")
        for wrong, right in SAY.items():
            sounds = sounds.replace(wrong, right)
        # Rosa tells the player what to do, so each sentence gets its own breath
        x = []
        for part in re.split(r"(?<=[.])\s+", sounds) if who == "rosa" else [sounds]:
            y, rate = k.create(part, voice=style, speed=speed, is_phonemes=True)
            x += [np.asarray(y, float), np.zeros(rate // 5)]
        x = np.concatenate(x[:-1])
        loud = np.flatnonzero(np.abs(x) > 0.01 * np.abs(x).max())
        x = x[max(loud[0] - rate // 20, 0): loud[-1] + rate // 8]
        g = gcd(SR, rate)
        bank.save("voice/" + sid, radio(signal.resample_poly(x, SR // g, rate // g), sid),
                  bus="Speech", rms=-20, peak=-2, quality=3)
    bank.close()
