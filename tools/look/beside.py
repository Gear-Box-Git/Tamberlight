#!/usr/bin/env python3
"""Puts pictures side by side with labels, and prints how their tones compare.

  beside.py OUT.jpg LABEL=picture.jpg LABEL=picture.png ...   [--across N] [--width W]
"""
import argparse
import numpy as np
from PIL import Image, ImageDraw


def tones(im):
    a = np.asarray(im.convert("RGB"), np.float32) / 255
    y = a @ [0.2126, 0.7152, 0.0722]
    p = np.percentile(y, [2, 25, 50, 75, 98])
    high, low = a.max(2), a.min(2)
    colour = np.mean((high - low) / np.maximum(high, 0.02))
    return "tones 2/25/50/75/98%: " + " ".join(f"{v:.2f}" for v in p) + f"  saturation {colour:.2f}  mean #" + "".join(f"{int(c * 255):02x}" for c in a.mean((0, 1)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out")
    p.add_argument("pictures", nargs="+")
    p.add_argument("--across", type=int, default=2)
    p.add_argument("--width", type=int, default=960)
    a = p.parse_args()
    cells = []
    for item in a.pictures:
        label, path = item.split("=", 1)
        im = Image.open(path).convert("RGB")
        print(f"{label:28} {tones(im)}")
        im = im.resize((a.width, round(im.height * a.width / im.width)), Image.LANCZOS)
        ImageDraw.Draw(im).text((13, 11), label, fill="black", font_size=22)
        ImageDraw.Draw(im).text((12, 10), label, fill="white", font_size=22)
        cells.append(im)
    rows = [cells[i:i + a.across] for i in range(0, len(cells), a.across)]
    tall = [max(c.height for c in r) for r in rows]
    sheet = Image.new("RGB", (a.width * a.across + 6 * (a.across - 1), sum(tall) + 6 * (len(rows) - 1)), "#111")
    y = 0
    for r, h in zip(rows, tall):
        for i, c in enumerate(r):
            sheet.paste(c, (i * (a.width + 6), y))
        y += h + 6
    sheet.save(a.out, quality=90)


if __name__ == "__main__":
    main()
