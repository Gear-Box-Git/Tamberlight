import contextlib, io, json, re, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare

W, H = 320, 180


def scene(seed):
    grid = np.random.default_rng(seed).integers(20, 230, (9, 16, 1), dtype=np.uint8).repeat(3, 2)
    return Image.fromarray(grid).resize((W, H), Image.Resampling.NEAREST)


class Compare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.cap, self.ref, self.out = (self.dir / n for n in ("cap", "ref", "out"))
        self.cap.mkdir(), self.ref.mkdir()
        (self.dir / "guide.md").write_text("| Wall | `#929699` | `#9A9EA0` |\n| Dray | text | White `#E4DDD2`, green `#1F4A38` |\n")
        shot = {"title": "T", "guide": "g", "look_for": ["</script>"], "palette": ["Wall"]}
        self.shots = [dict(shot, id="a", references=["r_a"]), dict(shot, id="b", references=["r_b"])]
        (self.dir / "shots.json").write_text(json.dumps({"size": [W, H], "shots": self.shots}))
        for i, n in enumerate("ab"):
            scene(i).save(self.cap / f"{n}.png")
            scene(i + 10).save(self.ref / f"r_{n}.jpg")

    def run_tool(self, *extra, out=None):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            try:
                code = compare.main(["--captures", str(self.cap), "--reference", str(self.ref), "--out", str(out or self.out),
                                     "--shots", str(self.dir / "shots.json"), "--guide", str(self.dir / "guide.md"), *extra])
            except SystemExit as e:
                code = e.code
        self.text = text.getvalue()
        return int(code)

    def flags(self):
        return json.loads((self.out / "review.json").read_text())["shots"][0]["flags"]

    def test_good_run_leaves_the_verdict_empty(self):
        self.assertEqual(self.run_tool(), 0, self.text)
        page = (self.out / "index.html").read_text()
        review = json.loads((self.out / "review.json").read_text())
        self.assertTrue(all(s["verdict"] == "" and s["fixes"] == [] for s in review["shots"]))
        with Image.open(self.out / "a_compare.png") as sheet:
            self.assertGreater(sheet.width, 2 * 1280)
        self.assertEqual(page.count("</script>"), 2)
        for text in (self.text, page, json.dumps(review)):
            self.assertNotIn("match", text.lower())

    def test_missing_capture_fails(self):
        (self.cap / "a.png").unlink()
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("MISSING CAPTURE", self.text)

    def test_missing_reference_is_stated(self):
        (self.ref / "r_a.jpg").unlink()
        self.assertEqual(self.run_tool(), 0)
        self.assertIn("MISSING REFERENCE r_a", self.text)
        self.assertIn("Missing reference: r_a", (self.out / "index.html").read_text())

    def bad(self, img, words):
        img.save(self.cap / "a.png")
        self.assertEqual(self.run_tool(), 1)
        self.assertIn(words, " ".join(self.flags()))

    def test_one_colour(self):
        noisy = np.random.default_rng(1).integers(100, 108, (H, W, 3), dtype=np.uint8)
        self.bad(Image.fromarray(noisy), "one-colour")

    def test_magenta_even_when_shaded(self):
        img = scene(0)
        img.paste((130, 10, 125), (0, 0, 20, 20))
        self.bad(img, "magenta")

    def test_wrong_size(self):
        self.bad(scene(0).resize((W, H + 2)), "wrong size")

    def test_see_through(self):
        img = scene(0).convert("RGBA")
        img.putpixel((0, 0), (0, 0, 0, 0))
        self.bad(img, "see-through")

    def test_reference_used_as_capture(self):
        self.bad(Image.open(self.ref / "r_a.jpg"), "reference picture")

    def test_same_frame_twice(self):
        scene(0).save(self.cap / "b.png")
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("same frame as shot 'a'", self.text)

    def test_unreadable_capture(self):
        (self.cap / "a.png").write_bytes(b"no")
        self.assertEqual(self.run_tool(), 1)
        self.assertIn("unreadable", self.text)

    def test_never_writes_into_a_checkout_or_over_a_review(self):
        (self.dir / "repo/.git").mkdir(parents=True)
        self.assertEqual(self.run_tool(out=self.dir / "repo/x"), 2)
        self.assertFalse((self.dir / "repo/x").exists())
        self.assertEqual(self.run_tool(out=self.cap), 2)
        self.run_tool()
        review = json.loads((self.out / "review.json").read_text())
        review["shots"][0]["verdict"] = "too dark"
        (self.out / "review.json").write_text(json.dumps(review))
        self.assertEqual(self.run_tool(), 2)

    def test_partial_run_says_so(self):
        self.assertEqual(self.run_tool("--only", "a"), 0)
        self.assertIn("1 of 2 shots", self.text)
        self.assertEqual(self.run_tool("--only", "zzz"), 2)

    def test_measures(self):
        img = Image.new("RGB", (W, H), "black")
        img.paste("white", (0, 0, W // 2, H))
        m = compare.measure(img, compare.read_palette(self.dir / "guide.md"), ["Wall"])
        self.assertAlmostEqual(m["near_black"], 0.5)
        self.assertAlmostEqual(m["blown_out"], 0.5)
        self.assertAlmostEqual(m["contrast"], 0.5)
        self.assertAlmostEqual(compare.colour_distance(img, img), 0)
        self.assertAlmostEqual(float(compare.distances([(0, 0, 0)], [(255, 255, 255)])[0, 0]), 100, 0)

    def test_real_shot_list_agrees_with_the_guide(self):
        guide = compare.REPO / "docs/STYLE_GUIDE.md"
        index = guide.read_text(encoding="utf-8").split("## 12. Image index")[1].split("### Stored")[0]
        shots = json.loads((compare.HERE / "shots.json").read_text(encoding="utf-8"))["shots"]
        self.assertLessEqual({"hangar", "cockpit", "descent", "pad", "street"}, {s["id"] for s in shots})
        for s in shots:
            self.assertLessEqual(set(s["references"]), set(re.findall(r"`(\w+)`", index)))
            self.assertLessEqual(set(s["palette"]), compare.read_palette(guide).keys())


if __name__ == "__main__":
    unittest.main()
