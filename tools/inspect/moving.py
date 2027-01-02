#!/usr/bin/env python3
"""Finds what flickers, and what changes with distance, in the pictures that `look_round.gd moving=1` takes.

    python3 tools/inspect/moving.py FOLDER [FOLDER ...] [--least 40]

Each view is there three times: as it is, the same again, and from 2 mm to the side. After moving=2 also with every mesh at its
finest, and with nothing left out for being far away. A colour that was nowhere near a spot before the camera moved a hair is a surface that flickers.
Prints the views by how much of them changes, and writes one picture of each with the spots marked (`moving/NAME.mark.jpg`).
"""
import argparse
import json
import pathlib

import numpy as np
from PIL import Image

KINDS = {"hair": ("flickers", 2, (255, 0, 255)), "fine": ("loses shape", 3, (255, 160, 0)), "near": ("left out", 3, (0, 220, 255))}
STEP = 22        # of 255: what the eye takes for another colour


def spread(a, r, pick):
    """The largest or smallest value within r pixels, for each colour."""
    for axis in (0, 1):
        out = a
        for d in range(1, r + 1):
            for s in (d, -d):
                b = np.roll(a, s, axis)
                cut = [slice(None)] * a.ndim
                cut[axis] = slice(0, d) if s > 0 else slice(-d, None)
                b[tuple(cut)] = a[tuple(cut)]
                out = pick(out, b)
        a = out
    return a


def new(a, b, r):
    """How far each pixel of b is from every colour that a has within r pixels."""
    return np.maximum(b - spread(a, r, np.maximum), spread(a, r, np.minimum) - b).max(2)


def lumps(mask, cell=8):
    """Pixels marked in patches: single ones, and lines a pixel or two thick, are edges."""
    h, w = mask.shape[0] // cell * cell, mask.shape[1] // cell * cell
    cells = mask[:h, :w].reshape(h // cell, cell, w // cell, cell)
    patch = (cells.sum((1, 3)) >= 7) & (cells.any(3).sum(1) >= 3) & (cells.any(1).sum(2) >= 3)
    keep = np.repeat(np.repeat(patch, cell, 0), cell, 1)
    out = np.zeros_like(mask)
    out[:h, :w] = mask[:h, :w] & keep
    return out


def compare(a, same, other, r):
    """The pixels where `other` shows something that `a` has nowhere near, leaving out what moves by itself (people, screens)."""
    still = spread(np.abs(a - same).max(2), 3, np.maximum) < STEP / 2
    return lumps((np.maximum(new(a, other, r), new(other, a, r)) > STEP) & still)


def look(folder, least):
    rows = []
    for f in sorted(pathlib.Path(folder, "moving").glob("*.a.png")):
        if not f.with_name(f.name[:-6] + ".hair.png").exists():       # still being taken
            continue
        name = f.name[:-6]
        load = lambda k: np.asarray(Image.open(f.with_name(f"{name}.{k}.png")).convert("RGB")).astype(np.int16)
        a, same = load("a"), load("same")
        row, mark = {"view": name}, None
        for k, (word, r, colour) in KINDS.items():
            if not f.with_name(f"{name}.{k}.png").exists():
                continue
            m = compare(a, same, load(k), r)
            row[word] = int(m.sum())
            if row[word] >= least:
                mark = a // 2 if mark is None else mark
                mark[m] = colour
                y, x = np.nonzero(m)
                row[word + " at"] = [int(np.median(x)), int(np.median(y))]
        if mark is not None:
            Image.fromarray(np.hstack([a, mark]).astype(np.uint8)).save(f.with_name(name + ".mark.jpg"))
            rows.append(row)
    return rows


if __name__ == "__main__":
    o = argparse.ArgumentParser()
    o.add_argument("folders", nargs="+")
    o.add_argument("--least", type=int, default=40)
    o = o.parse_args()
    for folder in o.folders:
        rows = look(folder, o.least)
        pathlib.Path(folder, "moving.json").write_text(json.dumps(rows, indent=1))
        for word in [k[0] for k in KINDS.values()]:
            for row in sorted((r for r in rows if r.get(word, 0) >= o.least), key=lambda r: -r[word])[:30]:
                print(f"{pathlib.Path(folder).name:28} {word:12} {row[word]:6}  {row['view']}  at {row[word + ' at']}")
