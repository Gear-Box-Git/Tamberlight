"""python3 -m unittest discover -s tools/build

Godot shows its own logo, and gives the game its own icon, wherever ours is missing, and says nothing."""
import struct
import unittest
from pathlib import Path

from build import has_icon

CLIENT = Path(__file__).parents[2] / "client"


def settings(name):
    """What a file of Godot's sets: the part and the key, and the value on that line."""
    found, part = {}, ""
    for line in (CLIENT / name).read_text("utf-8").splitlines():
        if line.startswith("["):
            part = line.strip("[]")
        elif "=" in line:
            key, value = line.split("=", 1)
            found[part, key] = value.strip('"')
    return found


class Logo(unittest.TestCase):
    def test_our_logo_and_icon_are_set_and_there(self):
        project = settings("project.godot")
        for key in ("boot_splash/image", "config/icon", "config/windows_native_icon"):
            path = project["application", key]
            self.assertTrue((CLIENT / path.removeprefix("res://")).is_file(), key)
        # Godot packs the other two by itself, but not this one. Then the window would have no icon at all.
        self.assertEqual("res://" + settings("export_presets.cfg")["preset.1", "include_filter"], project["application", "config/windows_native_icon"])

    def test_the_windows_program_gets_the_icon_in_every_size(self):
        presets = settings("export_presets.cfg")
        self.assertEqual(presets["preset.1.options", "application/modify_resources"], "true")
        self.assertEqual(presets["preset.1.options", "application/icon"], "res://boot/icon.ico")
        ico = (CLIENT / "boot/icon.ico").read_bytes()
        count = struct.unpack_from("<H", ico, 4)[0]
        self.assertEqual([ico[6 + 16 * i] for i in range(count)], [16, 32, 48, 64, 128, 0])

    def test_a_program_without_the_icon_is_found(self):
        ico = (CLIENT / "boot/icon.ico").read_bytes()
        self.assertTrue(has_icon(b"MZ" + ico, ico))
        self.assertFalse(has_icon(b"MZ" + ico[:-9], ico))


if __name__ == "__main__":
    unittest.main()
