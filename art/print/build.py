"""Draws the game's printed paper. From the repo root:

    python -m art.print.build            every set
    python -m art.print.build tern       one set
    python -m art.print.build --look tern /tmp/look     only pictures of each sheet, to check by eye

Needs node with Playwright (`npm i playwright`), numpy and pillow. Read README.md first.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "client/assets/print"
SETS = {                      # one picture each, loaded only where it is seen
    "tern": ["tern.html", "tern_books.html"],
    "gannet": ["gannet.html"],
    "commons": ["commons.html"],
    "drudge": ["drudge.html"],
    "ostrell": ["ostrell.html"],
    "nocturne": ["nocturne.html"],
    "corrin": ["corrin.html"],
    "harrow": ["harrow.html"],
    "workshop": ["workshop.html"],
    "forms": ["forms.html"],
    "windfall": ["windfall.html"],
    "stackhouse": ["stackhouse.html"],
    "patchwork": ["patchwork.html"],
    "burrow": ["burrow.html"],
    "vantry": ["vantry.html"],
    "lantern": ["lantern.html"],
    "goods": ["goods.html"],
    "fire": ["fire.html"],
}
# Plain patches in every set, so pins and tape cost no extra draw call.
PATCHES = {"back": "#DAD4C5", "tape": "#D8CDA6", "steel": "#8F9294", "pin_red": "#A3301F", "pin_blue": "#2F4B78", "pin_yellow": "#D2A12E", "pin_green": "#2C6B4C", "pin_white": "#E6E2D8"}
GAP = 8                       # picture dots of border round each sheet, so smaller copies of the picture stay clean


def draw(pages, folder):
    env = dict(os.environ)
    r = subprocess.run(["node", str(HERE / "render.cjs"), ",".join(str(HERE / "pages" / p) for p in pages), str(folder)], env=env)
    done = json.loads((Path(folder) / "list.json").read_text()) if (Path(folder) / "list.json").exists() else []
    return done, r.returncode


def pack(boxes, width):
    """Shelves, tallest first, and shorter sheets dropped into the space left over. boxes: name, w, h."""
    free, at, bottom = [], {}, 0
    for name, w, h in sorted(boxes, key=lambda b: (-b[2], -b[1])):
        fit = [f for f in free if f[2] >= w and f[3] >= h]
        if fit:
            f = min(fit, key=lambda f: (f[3] - h, f[2] - w))
        else:
            f = [0, bottom, width, h]
            bottom += h
        if f in free:
            free.remove(f)
        x, y, fw, fh = f
        at[name] = (x, y)
        if fh > h:
            free.append([x, y + h, w, fh - h])
        if fw > w:
            free.append([x + w, y, fw - w, fh])
    return at, bottom


def _paper(p):
    """The colour of the sheet itself: the commonest one in the picture."""
    c, n = np.unique(p[::3, ::3].reshape(-1, 3) // 4, axis=0, return_counts=True)
    return "#%02X%02X%02X" % tuple(int(v) * 4 + 2 for v in c[n.argmax()])


def build(name):
    with tempfile.TemporaryDirectory() as tmp:
        sheets, bad = draw(SETS[name], tmp)
        if bad:
            sys.exit(f"{name}: fix the sheets above")
        pics = {s["name"]: np.asarray(Image.open(Path(tmp) / (s["name"] + ".png")).convert("RGB")) for s in sheets}
    for k, c in PATCHES.items():
        pics["patch_" + k] = np.full((16, 16, 3), [int(c[i:i + 2], 16) for i in (1, 3, 5)], np.uint8)
    up = lambda n: -(-(n + 2 * GAP) // 4) * 4
    boxes = [(k, up(p.shape[1]), up(p.shape[0])) for k, p in pics.items()]
    best = None
    for width in (1024, 2048, 4096):
        if max(b[1] for b in boxes) <= width:
            at, h = pack(boxes, width)
            h = -(-h // 128) * 128
            if h <= 4096 and (best is None or width * h < best[0]):
                best = (width * h, width, h, at)
    _, w, h, at = best
    big = np.full((h, w, 3), 200, np.uint8)
    out = {"size": [w, h], "sheets": {}, "patches": {}}
    info = {s["name"]: s for s in sheets}
    for k, bw, bh in boxes:
        p, (x, y) = pics[k], at[k]
        ph, pw = p.shape[:2]
        big[y:y + bh, x:x + bw] = np.pad(p, ((GAP, bh - ph - GAP), (GAP, bw - pw - GAP), (0, 0)), "edge")
        box = [round((x + GAP) / w, 6), round((y + GAP) / h, 6), round((x + GAP + pw) / w, 6), round((y + GAP + ph) / h, 6)]
        if k in info:
            out["sheets"][k] = {"mm": info[k]["mm"], "uv": box, "paper": _paper(pics[k]), "text": info[k]["text"]}
        else:
            out["patches"][k[6:]] = [round((box[0] + box[2]) / 2, 6), round((box[1] + box[3]) / 2, 6)]
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(big).save(OUT / f"{name}.png", optimize=True)
    with open(HERE / "sets" / f"{name}.json", "w") as f:
        f.write("{\n" + ",\n".join(f' "{k}": ' + (json.dumps(v) if k == "size" else "{\n  " + ",\n  ".join(f'"{a}": {json.dumps(b, ensure_ascii=False)}' for a, b in v.items()) + "\n }") for k, v in out.items()) + "\n}\n")
    print(f"{name}: {len(sheets)} sheets, {w} x {h}, {w * h * 2 / 3 / 1e6:.1f} MB on the graphics card")


def main(args):
    if args[:1] == ["--look"]:
        os.makedirs(args[2], exist_ok=True)
        sys.exit(draw(SETS[args[1]], args[2])[1])
    for n in args or SETS:
        build(n)


if __name__ == "__main__":
    main(sys.argv[1:])
