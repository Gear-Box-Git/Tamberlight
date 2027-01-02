#!/usr/bin/env python3
"""Fetches the model that writes down what players say, Moonshine Tiny (English, MIT licence), 28 MB.

  speech_model.py [FOLDER]    puts it in FOLDER, or build/speech, unless it is there already

It is not in the repository because of its size. Without it the game works, and the setting says that it is missing.
"""
import hashlib, io, sys, tarfile, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = "https://registry.npmjs.org/@moonshine-ai/moonshine-js/-/moonshine-js-0.1.29.tgz"
WORDS = "https://files.pythonhosted.org/packages/54/47/20993e0676642cf05273b6b2fed13076a5b4028156c938dd86136bb71797/moonshine_voice-0.1.6-py3-none-manylinux_2_34_x86_64.whl"
# Each file's place in what is fetched, and its SHA-256.
FILES = {
    "encoder_model.onnx": (MODEL, "package/dist/model/tiny/quantized/encoder_model.onnx", "c6fc4b7bc5af75c0591fd157a1f3829b533d18e9769a888fd95a62e470dd4f4a"),
    "decoder_model_merged.onnx": (MODEL, "package/dist/model/tiny/quantized/decoder_model_merged.onnx", "eed87831c3a6103534aae7d47a5d485025c659a1323901513961c39fe8a1a367"),
    "tokenizer.bin": (WORDS, "moonshine_voice/assets/tiny-en/tokenizer.bin", "6884b35fd6377d4c4d32336a0bc152f36b64d1e45b6503683cdc238250a8472d"),
    "LICENCE.txt": (WORDS, "moonshine_voice-0.1.6.dist-info/licenses/LICENSE", "5da20e09cad096fb153b6c80b26c270027f9601285c498e571fc74fee5ab7157"),
}


def fetch(folder=ROOT / "build/speech"):
    def right(name):
        f = folder / name
        return f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == FILES[name][2]

    missing = [n for n in FILES if not right(n)]
    folder.mkdir(parents=True, exist_ok=True)
    for url in dict.fromkeys(FILES[n][0] for n in missing):
        print("downloading", url.rsplit("/", 1)[1], flush=True)
        with urllib.request.urlopen(url, timeout=120) as got:
            pack = io.BytesIO(got.read())
        # One file at a time and by name, so nothing else in there is ever written.
        read = zipfile.ZipFile(pack).read if url.endswith(".whl") else lambda inside, t=tarfile.open(fileobj=pack): t.extractfile(inside).read()
        for name in missing:
            if FILES[name][0] == url:
                (folder / name).write_bytes(read(FILES[name][1]))
    wrong = [n for n in FILES if not right(n)]
    if wrong:
        for n in wrong:
            (folder / n).unlink(missing_ok=True)
        sys.exit(f"speech model: {', '.join(wrong)}: checksum does not match")
    return folder


if __name__ == "__main__":
    print("speech model in", fetch(*map(Path, sys.argv[1:2])))
