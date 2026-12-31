"""Run from the repo root: python -m unittest art.print.test_print"""
import json
import re
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from . import build, sheet

HOLDS = ("one", "two", "four", "tape", "flat", "lying", "clip")


class Print(unittest.TestCase):
    def test_every_set_is_built_from_its_pages(self):
        for name, pages in build.SETS.items():
            html = "".join((build.HERE / "pages" / p).read_text() for p in pages)
            d = sheet.load(name)
            with Image.open(build.OUT / f"{name}.png") as im:
                self.assertEqual(list(im.size), d["size"], f"{name}: run python -m art.print.build {name}")
            wanted = {}
            for tag in re.findall(r'<section[^>]*data-size="[^>]*>', html):
                wanted[re.search(r'\bid="(\w+)"', tag)[1]] = [int(n) for n in re.search(r'data-size="(\d+)x(\d+)"', tag).groups()]
            self.assertTrue(wanted)
            for s, mm in wanted.items():
                self.assertEqual(d["sheets"].get(s, {}).get("mm"), mm, f"{name}/{s}: run python -m art.print.build {name}")

    def test_the_game_keeps_every_set_small_and_readable_from_afar(self):
        for name in build.SETS:
            how = (build.OUT / f"{name}.png.import").read_text().splitlines()
            for line in ("compress/mode=2", "mipmaps/generate=true", "detect_3d/compress_to=0"):
                self.assertIn(line, how, f"{name}: see art/print/README.md")

    def test_no_two_sheets_share_a_piece_of_the_picture(self):
        for name in build.SETS:
            d = sheet.load(name)
            seen = np.zeros((d["size"][1] // 4 + 1, d["size"][0] // 4 + 1), int)
            for s in d["sheets"].values():
                u0, v0, u1, v1 = s["uv"]
                seen[int(v0 * d["size"][1] / 4) + 1:int(v1 * d["size"][1] / 4), int(u0 * d["size"][0] / 4) + 1:int(u1 * d["size"][0] / 4)] += 1
            self.assertEqual(seen.max(), 1, name)

    def test_paper_is_thin_faces_out_and_stays_off_the_wall(self):
        for name in build.SETS:
            for s in sheet.load(name)["sheets"]:
                w, h = sheet.size(name, s)
                for hold in HOLDS:
                    paper, shadow = sheet.build(name, s, hold=hold)
                    v = np.array(paper.v)
                    self.assertGreater(v[:, 2].min(), shadow.v[0][2] if hold != "flat" else 0, (s, hold))
                    self.assertLess(v[:, 2].max(), .035, (s, hold))
                    self.assertLess(np.abs(v[:, 0]).max(), w / 2 + .02, (s, hold))
                    self.assertGreater(paper.normals()[0][2], .8, (s, hold))
                    self.assertTrue(all(n[2] > 0 for n in shadow.normals()), (s, hold))


if __name__ == "__main__":
    unittest.main()
