"""The figures painted on armour: one strip, ten equal boxes, white on black. Run it to write client/assets/gear/tex/digits.png."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, HERE = 96, 160, Path(__file__).parent
font = ImageFont.truetype(str(HERE / "fonts/BarlowCondensed-SemiBold.ttf"), 196)
strip = Image.new("L", (W * 10, H), 0)
for n in range(10):
    box = font.getbbox(str(n))
    glyph = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
    ImageDraw.Draw(glyph).text((-box[0], -box[1]), str(n), 255, font)
    # Every figure as tall as the rest, with room round it so that small copies do not run together.
    high = H - 20
    wide = min(W - 14, round(glyph.width * high / glyph.height))
    glyph = glyph.resize((wide, high), Image.LANCZOS)
    strip.paste(glyph, (W * n + (W - wide) // 2, 10))
strip.save(HERE.parents[1] / "client/assets/gear/tex/digits.png")
