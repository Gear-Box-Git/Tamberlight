"""Draws the fine, repeating pictures of the work clothes (drill weave, leather grain) and writes their materials.

    python art/character/clothes_fine.py

One picture covers clothes.WEAVE metres, 46 mm. Run it again after Godot has imported new pictures once, to set how. The two .tres
files repeat what the .glb files say and add the fine pictures; every work_*.glb.import points at them.
"""
import glob
import os
import re

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(f"{HERE}/../../client/assets/character")
N = 512
TINT = "Color(0.358, 0.443, 0.485, 1)"           # clothes.py's TINT as Godot shows it


def save(name, h, shade, slope, much):
    """Relief h (0..1) as a normal map, shade as a grey that multiplies; `much` is how far it takes over."""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * slope
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * slope
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n[:6, :6] = 0, 0, 1                          # metal takes this corner
    shade = np.clip(shade, 0, 1)
    shade[:6, :6] = 1
    Image.fromarray((n * 127.5 + 128).clip(0, 255).astype(np.uint8)).save(f"{OUT}/tex/{name}_normal.png", optimize=True)
    g = (shade * 255).astype(np.uint8)
    Image.fromarray(np.stack([g, g, g, np.full_like(g, int(much * 255))], -1)).save(f"{OUT}/tex/{name}_shade.png", optimize=True)


def drill():
    """Cotton drill: every thread goes over two and under one, which draws slanting ribs."""
    rng = np.random.default_rng(3)
    count = 66                                   # threads across the picture; a multiple of three so that it repeats
    y, x = np.mgrid[:N, :N] / N * count
    slub = gaussian_filter(rng.normal(size=(N, N)), (3, 22), mode="wrap")
    slub2 = gaussian_filter(rng.normal(size=(N, N)), (22, 3), mode="wrap")
    slub, slub2 = slub / slub.std(), slub2 / slub2.std()
    x, y = x + .10 * slub2, y + .10 * slub
    i, j = np.floor(x), np.floor(y)
    u, v = x - i - .5, y - j - .5
    over = (i + j) % 3 != 0
    warp = np.sqrt(np.maximum(1 - (2 * u) ** 2, 0)) * (.55 + .45 * np.cos(v * np.pi * .7))
    weft = np.sqrt(np.maximum(1 - (2 * v) ** 2, 0)) * (.55 + .45 * np.cos(u * np.pi * .7))
    h = np.where(over, .35 + .65 * warp, .55 * weft)
    h = gaussian_filter(h, .8, mode="wrap") + .03 * gaussian_filter(rng.normal(size=(N, N)), 1, mode="wrap")
    tone = rng.normal(size=count)
    shade = .62 + .36 * h + .018 * np.where(over, tone[i.astype(int) % count], np.roll(tone, 7)[j.astype(int) % count]) + .022 * slub
    save("work_drill", h, shade, 4.0, .34)


def grain():
    """Leather: small pebbles with creases between them, and a few pores."""
    rng = np.random.default_rng(8)
    p = rng.random((1500, 2))
    for _ in range(3):                           # even them out a little
        g = np.stack(np.meshgrid(np.arange(128), np.arange(128)), -1).reshape(-1, 2) / 128
        near = cKDTree(p, boxsize=1).query(g)[1]
        d = (g - p[near] + .5) % 1 - .5
        p = (p + .7 * np.stack([np.bincount(near, d[:, k], len(p)) for k in (0, 1)], 1) / np.maximum(np.bincount(near, minlength=len(p)), 1)[:, None]) % 1
    y, x = np.mgrid[:N, :N] / N
    d, k = cKDTree(p, boxsize=1).query(np.stack([x, y], -1).reshape(-1, 2) % 1, k=2)
    gap = ((d[:, 1] - d[:, 0]) * 40).reshape(N, N)
    big = gaussian_filter(rng.normal(size=(N, N)), 14, mode="wrap")
    h = 1 - np.exp(-(gap / .30) ** 1.4) + .25 * rng.normal(size=1500)[k[:, 0]].reshape(N, N) * np.minimum(gap, .4)
    h = gaussian_filter(h, 1.2, mode="wrap") + .25 * big / big.std() * .2
    save("work_grain", h, .55 + .42 * np.clip(h, 0, 1), 3.2, .45)


TRES = """[gd_resource type="StandardMaterial3D" load_steps=6 format=3]

[ext_resource type="Texture2D" path="res://assets/character/tex/work_color.jpg" id="1"]
[ext_resource type="Texture2D" path="res://assets/character/tex/work_normal.png" id="2"]
[ext_resource type="Texture2D" path="res://assets/character/tex/work_orm.jpg" id="3"]
[ext_resource type="Texture2D" path="res://assets/character/tex/{fine}_shade.png" id="4"]
[ext_resource type="Texture2D" path="res://assets/character/tex/{fine}_normal.png" id="5"]

[resource]
resource_name = "{name}"
cull_mode = 2
albedo_color = {colour}
albedo_texture = ExtResource("1")
metallic = 1.0
metallic_texture = ExtResource("3")
metallic_texture_channel = 2
roughness_texture = ExtResource("3")
roughness_texture_channel = 1
normal_enabled = true
normal_scale = {bump}
normal_texture = ExtResource("2")
ao_enabled = true
ao_texture = ExtResource("3")
detail_enabled = true
detail_blend_mode = 3
detail_uv_layer = 1
detail_albedo = ExtResource("4")
detail_normal = ExtResource("5")
"""


def materials():
    for f, name, fine, colour, bump in (("work_suit", "suit", "work_drill", TINT, 1.8), ("work_gear", "suit_gear", "work_grain", "Color(1, 1, 1, 1)", 1.7)):
        with open(f"{OUT}/{f}.tres", "w") as o:
            o.write(TRES.format(name=name, fine=fine, colour=colour, bump=bump))
    use = ", ".join(f'"{m}": {{"use_external/enabled": true, "use_external/path": "res://assets/character/{f}.tres"}}' for m, f in (("suit", "work_suit"), ("suit_gear", "work_gear")))
    for path in glob.glob(f"{OUT}/work_*.glb.import"):
        with open(path) as f:
            text = f.read()
        text = re.sub(r"^_subresources=\{.*?^(?=gltf/)", "_subresources={\"materials\": {" + use + "}}\n", text, flags=re.M | re.S)
        with open(path, "w") as f:
            f.write(text)
    for path in glob.glob(f"{OUT}/tex/work_*_*.png.import"):       # imports.py sees only what the .glb files name
        with open(path) as f:
            text = f.read()
        for key, value in {"compress/mode": 2, "compress/normal_map": 1 if "normal" in path else 2, "mipmaps/generate": "true", "detect_3d/compress_to": 0}.items():
            text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
        with open(path, "w") as f:
            f.write(text)


if __name__ == "__main__":
    drill()
    grain()
    materials()
