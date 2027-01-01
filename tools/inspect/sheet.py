#!/usr/bin/env python3
"""Lays pictures from look_round.gd out on labelled sheets, so many can be judged at once.

    python3 tools/inspect/sheet.py /tmp/look [--only TEXT] [--columns 3] [--rows 3] [--wide 640]

Writes sheet_01.jpg and so on into the same folder. A yellow label means the machine saw the back of a surface
or a hole in that picture; the picture beside it ending in .check.png shows where."""
import argparse, json, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageStat


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--only", default="")
    p.add_argument("--columns", type=int, default=3)
    p.add_argument("--rows", type=int, default=3)
    p.add_argument("--wide", type=int, default=640)
    p.add_argument("--name", default="sheet")
    p.add_argument("--lift", action="store_true", help="brighten dark pictures so that shapes can be judged, and say how dark they were")
    a = p.parse_args()
    views = json.loads((a.folder / "views.json").read_text())["views"]
    views = [v for v in views if re.search(a.only, v["name"]) and (a.folder / f"{v['name']}.jpg").exists()]
    font = ImageFont.load_default(18)
    many = a.columns * a.rows
    for k in range(0, len(views), many):
        some = views[k:k + many]
        w, h = Image.open(a.folder / f"{some[0]['name']}.jpg").size
        tall = a.wide * h // w
        sheet = Image.new("RGB", (a.wide * a.columns, (tall + 24) * -(-len(some) // a.columns)))
        pen = ImageDraw.Draw(sheet)
        for i, v in enumerate(some):
            x, y = i % a.columns * a.wide, i // a.columns * (tall + 24)
            im = Image.open(a.folder / f"{v['name']}.jpg").resize((a.wide, tall), Image.LANCZOS)
            mean = ImageStat.Stat(im.convert("L")).mean[0]
            if a.lift and mean < 60:
                im = im.point([round(255 * (k / 255) ** (.45 if mean < 25 else .62)) for k in range(256)] * 3)
            sheet.paste(im, (x, y + 24))
            bad = v.get("backs", 0) > 0.0005 or (v.get("inside") and v.get("holes", 0) > 0.0005)
            note = f"  backs {v.get('backs', 0):.2%} holes {v.get('holes', 0):.2%}" if bad else ""
            if a.lift and mean < 60:
                note += f"  DARK {mean / 2.55:.0f}%, brightened"
            pen.text((x + 4, y + 2), v["name"] + note, (255, 220, 0) if bad else (255, 255, 255), font)
        sheet.save(a.folder / f"{a.name}_{k // many + 1:02}.jpg", quality=88)
    print(f"{len(views)} pictures, {-(-len(views) // many)} sheets")


if __name__ == "__main__":
    main()
