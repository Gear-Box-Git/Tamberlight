"""How the pictures inside ship models are stored. python3 -m unittest discover -s tools/build"""
import tempfile, unittest
from pathlib import Path
from unittest import mock

import build

FRESH = 'importer="texture"\n"generator_parameters": {}\ncompress/mode=0\ncompress/high_quality=false\ncompress/normal_map=0\n'


class Packing(unittest.TestCase):
    def test_bumps_are_not_rounded_off_in_squares(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(build, "CLIENT", Path(t)):
            def settings(ship, kind):
                return (Path(t) / "assets/ships" / ship / f"in_t_walnut_{kind}.jpg.import").read_text("utf-8")
            for ship in ("nocturne", "tern"):
                for kind in ("col", "nrm", "orm"):
                    f = Path(t) / "assets/ships" / ship / f"in_t_walnut_{kind}.jpg.import"
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(FRESH, "utf-8")
            self.assertTrue(build.pack_pictures())
            self.assertFalse(build.pack_pictures(), "a second look finds nothing to change")
            for kind in ("col", "nrm", "orm"):
                self.assertIn("compress/mode=2", settings("nocturne", kind))
                self.assertIn(f"compress/normal_map={int(kind == 'nrm')}", settings("nocturne", kind))
                # the Tern's are stored in the finest way, which has no squares
                self.assertIn("compress/high_quality=true", settings("tern", kind))


if __name__ == "__main__":
    unittest.main()
