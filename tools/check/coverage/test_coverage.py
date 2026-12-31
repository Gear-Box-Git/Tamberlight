import contextlib, io, json, struct, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coverage, ticks


def glb(*names):
    body = json.dumps({"asset": {"version": "2.0"}, "nodes": [{"name": n} for n in names] + [{}]}).encode()
    body += b" " * (-len(body) % 4)
    return struct.pack("<4sIIII", b"glTF", 2, 20 + len(body), len(body), 0x4E4F534A) + body


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()

    def put(self, path, data=""):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())

    def call(self, main, *args):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            try:
                code = main(["--root", str(self.root), *args])
            except SystemExit as e:
                code = e.code
        self.text = text.getvalue()
        return code


class Coverage(Base):
    def cover(self, manifest=None):
        self.put("covered.json", json.dumps(manifest or {}))
        return self.call(coverage.main, "--manifest", str(self.root / "covered.json"))

    def test_empty(self):
        self.assertEqual(self.cover(), 0)
        self.assertIn("nothing to cover yet", self.text)

    def test_untested_things_fail(self):
        self.put("data/ships/tern.ron", '// "x"\nShip(name: "Tern")')
        self.put("data/jobs/all.ron", '[(id: "first"), /* id: "no" */ (id: "second")]')
        self.put("client/assets/ships/tern.glb", glb("door_hold", "door_hold", "seat_pilot", "col_door_x", "doorbell", "hull"))
        self.assertEqual(self.cover(), 1)
        found = [l.removeprefix("UNTESTED ") for l in self.text.splitlines() if l.startswith("UNTESTED")]
        self.assertEqual(found, ["ship:tern", "job:all/first", "job:all/second", "door:ships/tern.glb#door_hold",
                                 "door:ships/tern.glb#door_hold~2", "seat:ships/tern.glb#seat_pilot"])

    def test_covered(self):
        self.put("data/ships/tern.ron", "()")
        self.put("client/assets/a.glb", glb("lift_a"))
        self.put("tests/t.rs", "fn lifts() {}")
        self.assertEqual(self.cover({"ship:tern": ["tests/t.rs"], "lift:*": ["tests/t.rs::lifts"]}), 0, self.text)
        self.assertIn("1 only through a wildcard", self.text)

    def test_bad_manifest_entries_do_not_count(self):
        self.put("data/ships/tern.ron", "()")
        self.put("tests/t.rs", "")
        (self.root.parent / "outside.rs").write_text("")
        for key, tests in (("ship:tern", ["tests/gone.rs"]), ("ship:tern", ["tests/t.rs::nope"]), ("ship:tern", []),
                           ("ship:tern", ["tests"]), ("ship:tern", ["../outside.rs"]), ("*", ["tests/t.rs"])):
            with self.subTest(key=key, tests=tests):
                self.assertEqual(self.cover({key: tests}), 1)
                self.assertIn("UNTESTED ship:tern", self.text)
                self.assertIn("PROBLEM", self.text)

    def test_unreadable_data_fails(self):
        for path, data in (("client/assets/a.glb", b"version https://git-lfs"), ("client/assets/a.glb", glb("door_a")[:-8]),
                           ("data/jobs/a.ron", "[1, 2]"), ("data/jobs/a.ron", "")):
            with self.subTest(path=path, data=data):
                self.put(path, data)
                self.assertEqual(self.cover(), 1)
                self.assertIn("PROBLEM " + path, self.text)
                (self.root / path).unlink()

    def test_each_key_of_a_map_counts(self):
        self.put("data/jobs/all.ron", '{ "a": (to: "x: {", pay: [("k", 1)]), // "no": 1\n "b": (at: { "in": 2 }) }')
        self.cover()
        self.assertIn("UNTESTED job:all/a\nUNTESTED job:all/b\n", self.text)
        self.assertIn("job 2,", self.text)

    def test_warns_when_one_file_seems_to_hold_many(self):
        self.put("data/ships/all.ron", 'Ships(list: [(id: "a"), (id: "b")])')
        self.cover()
        self.assertIn("has 2 ids inside", self.text)


class Ticks(Base):
    def tick(self, text):
        self.put("docs/REQUIREMENTS.md", text)
        return self.call(ticks.main)

    def test_good_evidence(self):
        self.put("crates/a/src/lib.rs", "#[test]\nfn t() {}")
        self.put("tests/delivery.ron", "()")
        self.put("captures/pad 1.png", b"x")
        for link in ("../crates/a/src/lib.rs#L1", "/tests/delivery.ron", "../captures/pad%201.png"):
            with self.subTest(link=link):
                self.assertEqual(self.tick(f"- [ ] **A**\n- [x] **ABC-001** done [proof]({link})\n"), 0, self.text)
        self.assertEqual(self.tick("- [X] **ABC-001** done\n  [proof](/tests/delivery.ron)\n"), 0, self.text)

    def test_bad_evidence(self):
        self.put("README.md", "words")
        for rest in ("no link", "[p](../tests/gone.rs)", "[p](../README.md)", "[p](https://example.com/t.rs)",
                     "`tests/t.rs`", "\n- [ ] next [p](../README.md)"):
            with self.subTest(rest=rest):
                self.assertEqual(self.tick(f"- [x] **ABC-001** {rest}\n"), 1)
                self.assertIn("ABC-001", self.text)

    def test_evidence_by_name(self):
        self.put("crates/a/src/t.rs", "#[test]\nfn it_works() {}")
        self.put("crates/a/tests/u.rs", "#[test]\nfn so_does_it() {}")
        for text, code in (("_Test:_ `it_works` in `crates/a/src/t.rs`.", 0), ("_Evidence:_ `crates/a/src/t.rs`: `it_works`.", 0),
                           ("_Evidence:_ `crates/a/src/t.rs`: `it_works`; `tests/u.rs`: `so_does_it`", 0),
                           ("_Test:_ `it_worked` in `crates/a/src/t.rs`.", 1), ("_Test:_ `it_works` in `crates/a/gone.rs`.", 1),
                           ("_Test:_ `it_works`.", 1), ("_Evidence:_ someone looked", 1)):
            with self.subTest(text=text):
                self.assertEqual(self.tick(f"- [x] **ABC-001** done {text}\n"), code, self.text)

    def test_unticked_and_changed_format(self):
        self.assertEqual(self.tick("- [ ] **ABC-001** tick with `[x]`\n"), 0)
        self.assertEqual(self.tick("nothing here\n"), 1)


if __name__ == "__main__":
    unittest.main()
