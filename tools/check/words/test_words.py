import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import words


class Words(unittest.TestCase):
    def test_this_repository_has_only_known_faults(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = words.main([])
        self.assertEqual(code, 0, said.getvalue())

    def test_an_unlisted_fault_and_a_mended_one_both_fail(self):
        known = json.loads((words.HERE / "known.json").read_text(encoding="utf-8"))
        gone = next(iter(known))
        for change in ({k: v for k, v in known.items() if k != gone}, {**known, "key that does nothing: use": ""}):
            with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
                file = Path(tmp) / "known.json"
                file.write_text(json.dumps(change), encoding="utf-8")
                self.assertEqual(words.main(["--known", str(file)]), 1)

    def test_reads_enums_and_blocks(self):
        rust = "pub enum A {\n    /// Not This.\n    One,\n    Two { x: u8 },\n    Three(u8), // Four\n}\n"
        self.assertEqual(words.enum(rust, "A"), ["One", "Two", "Three"])
        self.assertEqual(words.block("const A := {\n\t\"x\": 1,\n}\nvar b", "const A"), "const A := {\n\t\"x\": 1,\n}")


if __name__ == "__main__":
    unittest.main()
