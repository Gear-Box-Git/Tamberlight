"""python tools/check/anim/test_reverse.py
Made-up lines that must each be caught, ones that must not, and the real client tree, which must pass."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reverse  # noqa: E402

BAD = [
    'player.play_backwards("open")',
    'player.play_section_backwards("open", 0.0, 1.0)',
    'player.play("open", -1, -1.0, true)',
    'player.play("open", 0.2, -rate)',
    'player.play(\n\t"open",\n\t-1.0,\n\t-2.0)',
    'player.play_section("open", 0.0, 1.0, -1.0, -1.0)',
    'player.speed_scale = -1.0',
    'player.speed_scale *= -1.0',
    'player.set_speed_scale(-rate)',
    'var custom_speed := -1.0',
    'tree["parameters/walk_pace/scale"] = -1.0',
    'tree.set("parameters/TimeScale/scale", -_rate)',
    'clip.loop_mode = Animation.LOOP_PINGPONG',
    'clip.loop_mode = 2',
    'var spin_speed := -2.0',
    'const SPEED: float = -0.5',
    'door.speed *= -1',
    'data["speed"] = -1.4',
]
GOOD = [
    'player.play("open")',
    'director.play("ui/ok", -8.0)',
    'player.play("open", -1, 1.0)',
    'player.speed_scale = 1.0',
    'tree["parameters/%s_pace/scale" % playing] = _rate',
    'clip.loop_mode = Animation.LOOP_LINEAR',
    'if speed == -1.0:',
    'if speed <= -1.0:',
    'speed -= 1.0',
    'var speed := absf(-1.0)',
    'position.x = -2.0',
    '# player.play_backwards("open")',
    'print("#") # speed = -1.0',
    'player.play_backwards("open")  # reverse: a door shuts as it opened',
    'player.play(\n\t"open", -1,\n\t-1.0, true)  # reverse: stands up as they sat down',
]


class Reverse(unittest.TestCase):
    def test_each_kind_is_caught(self):
        for line in BAD:
            with self.subTest(line=line):
                self.assertTrue(reverse.faults("func f():\n\t" + line + "\n"))

    def test_what_is_not_reverse_passes(self):
        for line in GOOD:
            with self.subTest(line=line):
                self.assertEqual(reverse.faults("func f():\n\t" + line + "\n"), [])

    def test_a_marker_needs_a_reason_and_only_covers_its_line(self):
        self.assertTrue(reverse.faults('a.play_backwards("x")  # reverse:\n'))
        found = reverse.faults('a.play_backwards("x")  # reverse: shuts\nb.play_backwards("y")\n')
        self.assertEqual([f[0] for f in found], [2])

    def test_scenes_and_resources(self):
        for text in ['speed_scale = -1.0', 'speed = -5.0', '"loop_mode": 2,', 'parameters/TimeScale/scale = -1.0', '"settings/loop_mode": 2']:
            with self.subTest(text=text):
                self.assertTrue(reverse.faults("[node]\n" + text + "\n", ".tscn"))
        self.assertEqual(reverse.faults('speed = -5.0 ; reverse: a fan that draws in\n', ".tres"), [])

    def test_files_and_exit(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(reverse.main([folder]), 2)
            Path(folder, "a.wav.import").write_text("edit/loop_mode=2\n")
            Path(folder, "a.gd").write_text('a.play("x")\n')
            self.assertEqual(reverse.main([folder]), 0)
            Path(folder, "b.glb.import").write_text('"settings/loop_mode": 2\n')
            self.assertEqual(reverse.main([folder]), 1)
        self.assertIn("b.glb.import:1: ping-pong loop", out.getvalue())

    def test_the_client_passes(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            status = reverse.main([])
        self.assertEqual(status, 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
