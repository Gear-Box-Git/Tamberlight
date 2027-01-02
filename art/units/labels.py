"""The small plates on units and hatches: one sheet of words. Run it to write client/assets/units/labels.png.

Cells of 512 x 96, two across: eight kinds down the left, seven makers and the hatch's own plate down the right, in the order
client/engineering/unit_look.gd lists them. Below them five sizes, 0 to 4, each 204 wide. White is the plate, black the words:
the shader gives them their colours.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "art/print/fonts"
W, H = 512, 96
KINDS = ["REACTOR", "COOLER", "SHIELD", "LONG DRIVE", "AIR PLANT", "SCANNER", "ENGINES", "TANKS"]
MAKERS = [("HARROW", "BarlowCondensed-ExtraBold.ttf", 78, 14), ("OSTRELL", "StardosStencil-Bold.ttf", 66, 8), ("Reefwright", "Barlow-Regular.ttf", 70, 2),
          ("DRAY & SONS", "Barlow-Bold.ttf", 66, 0), ("CALLOWAY & FINCH", "Vollkorn.ttf", 48, 3), ("HALLORAN 44", "BarlowCondensed-Bold.ttf", 74, 3),
          ("patchwork union", "Kalam-Bold.ttf", 62, 0)]
sheet = Image.new("L", (1024, 1024), 255)
draw = ImageDraw.Draw(sheet)


def line(words, font, size, gap, box):
    """Words in the middle of a box, with the letters `gap` apart, made smaller if they would not fit."""
    x0, y0, w, h = box
    while True:
        f = ImageFont.truetype(str(FONTS / font), size)
        wide = sum(f.getlength(c) + gap for c in words) - gap
        if wide < w - 36:
            break
        size -= 2
    top, low = f.getbbox(words)[1], f.getbbox(words)[3]
    x, y = x0 + (w - wide) / 2, y0 + (h - (low - top)) / 2 - top
    for c in words:
        draw.text((x, y), c, 0, f)
        x += f.getlength(c) + gap


def edge(x, y, w, h):
    draw.rounded_rectangle((x + 5, y + 5, x + w - 6, y + h - 6), 10, outline=0, width=3)


for i, kind in enumerate(KINDS):
    line(kind, "BarlowCondensed-Bold.ttf", 84, 4, (0, i * H, W, H))
for i, (name, font, size, gap) in enumerate(MAKERS):
    line(name, font, size, gap, (W, i * H, W, H))
    edge(W, i * H, W, H)
line("TURN, THEN SWING OPEN", "BarlowCondensed-Bold.ttf", 58, 2, (W, 7 * H, W, H))
edge(W, 7 * H, W, H)
for n in range(5):
    line(f"SIZE {n}", "BarlowCondensed-Bold.ttf", 78, 0, (n * 204, 8 * H, 204, H))
sheet.save(ROOT / "client/assets/units/labels.png", optimize=True)
