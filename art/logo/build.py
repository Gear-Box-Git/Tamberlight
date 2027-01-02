#!/usr/bin/env python3
"""Makes the start-up picture and the game's icon files. Needs cairosvg and Pillow.

  python3 art/logo/build.py

gearyforge.svg is a clean redraw of Stephen's logo, which came as a small picture. The icon is the one that the installer
has (crates/tl-update/icon.ico, drawn by crates/tl-update/src/draw.rs), so that the game and its installer look alike."""
import io
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).parents[2]
BOOT = ROOT / "client/boot"
DARK = "#080b11"  # also boot_splash/bg_color in client/project.godot, which fills what a screen of another shape leaves
SIZE = (2560, 1440)
WIDE = 1180

logo = Image.open(io.BytesIO(cairosvg.svg2png(url=str(Path(__file__).with_name("gearyforge.svg")), output_width=WIDE)))
splash = Image.new("RGB", SIZE, DARK)
splash.paste(logo, ((SIZE[0] - logo.width) // 2, (SIZE[1] - logo.height) // 2), logo)
splash.save(BOOT / "splash.png", optimize=True)

with Image.open(ROOT / "crates/tl-update/icon.ico") as ico:
    have = {w: ico.ico.getimage((w, w)).convert("RGBA") for w, _ in ico.ico.sizes()}
# The sizes that Godot puts into a Windows program. Those the installer has are kept as they are.
sizes = [have.get(w) or have[256].resize((w, w), Image.Resampling.LANCZOS) for w in (16, 32, 48, 64, 128, 256)]
sizes[-1].save(BOOT / "icon.ico", sizes=[i.size for i in sizes], append_images=sizes[:-1])
sizes[-1].save(BOOT / "icon.png", optimize=True)
