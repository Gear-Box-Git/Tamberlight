"""How the pictures inside ship models are stored. python3 -m unittest discover -s tools/build"""
import json, struct, tempfile, unittest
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


class Unpacked(unittest.TestCase):
    def test_a_model_whose_pictures_are_gone_is_imported_again(self):
        """The rover stopped every group: a cache held Godot's copy of it, but not the pictures that the copy needs."""
        with tempfile.TemporaryDirectory() as t, mock.patch.object(build, "CLIENT", Path(t)):
            folder, copies = Path(t) / "assets/vehicles/cob", Path(t) / ".godot/imported"
            folder.mkdir(parents=True)
            copies.mkdir(parents=True)
            inside = json.dumps({"images": [{"name": "t_deck_col", "mimeType": "image/jpeg", "bufferView": 0}, {"name": "palette_col", "mimeType": "image/png", "bufferView": 1}, {"uri": "elsewhere.png"}]}).encode()
            for name in ("whole", "bare", "plain"):
                (folder / f"{name}.glb").write_bytes(b"glTF" + struct.pack("<IIII", 2, 20 + len(inside), len(inside), 0x4E4F534A) + inside)
                (folder / f"{name}.glb.import").write_text(f"gltf/embedded_image_handling={int(name != 'plain')}\n")
                (copies / f"{name}.glb-abc.md5").write_text("")
            for picture in ("whole_t_deck_col.jpg", "whole_palette_col.png", "bare_t_deck_col.jpg"):
                (folder / picture).write_bytes(b"")
            build.models_without_pictures()
            self.assertEqual(sorted(f.name for f in copies.iterdir()), ["plain.glb-abc.md5", "whole.glb-abc.md5"])

    def test_the_cache_keeps_every_picture_that_git_leaves_out(self):
        """Where Godot unpacks pictures beside a model, git ignores them, so the build machines must keep them with Godot's copies."""
        kept = (build.ROOT / ".github/workflows/ci.yml").read_text("utf-8").split("path: &imported |")[1].split("key:")[0].split()
        for f in build.CLIENT.glob("assets/*/.gitignore"):
            for line in f.read_text("utf-8").splitlines():
                if line.startswith("*/"):
                    self.assertIn(f"client/assets/{f.parent.name}/{line}", kept)


if __name__ == "__main__":
    unittest.main()
