"""python3 -m unittest discover -s tools/build

Faults in the client's scripts that Godot only minds in a finished game, which takes 20 minutes to make."""
import re
import unittest
from pathlib import Path

CLIENT = Path(__file__).parents[2] / "client"


def unwritten(scripts):
    """Calls to functions such as _exit_tree() that neither the script nor what it extends has written.
    Godot's tools let those pass. A finished game refuses the whole script, and every script that uses it."""
    bare = {at: re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|#[^\n]*', '""', text) for at, text in scripts.items()}
    named = {m[1]: at for at, text in scripts.items() for m in re.finditer(r"^class_name (\w+)", text, re.M)}

    def written(at, seen=()):
        mine = set(re.findall(r"\bfunc (_\w+)", bare[at]))
        of = re.search(r'^(?:class_name \w+ )?extends (?:"res://([^"]+)"|(\w+))', scripts[at], re.M)
        up = of and (of[1] or named.get(of[2]))
        return mine | (written(up, (*seen, at)) if up in scripts and up not in seen else set())

    found = []
    for at, text in bare.items():
        have = written(at)
        for m in re.finditer(r"(?<![\w.$%])(?:self\.)?(?<!func )(_[a-z]\w*)\(", text):
            if m[1] not in have:
                found.append(f"{at}:{text.count(chr(10), 0, m.start()) + 1}: {m[1]}()")
    return found


class Unwritten(unittest.TestCase):
    def test_no_script_calls_a_function_that_nobody_wrote(self):
        scripts = {p.relative_to(CLIENT).as_posix(): p.read_text("utf-8") for p in CLIENT.rglob("*.gd") if ".godot" not in p.parts}
        self.assertGreater(len(scripts), 100)
        self.assertEqual(unwritten(scripts), [])

    def test_it_finds_one_and_looks_in_what_a_script_extends(self):
        scripts = {
            "a.gd": "class_name A\nextends Control\nfunc _leave() -> void:\n\tpass\n",
            "b.gd": "class_name B\nextends A\nfunc go() -> void:\n\t_leave() # _ready()\n\tprint(\"_draw()\")\n\t_exit_tree()\n",
        }
        self.assertEqual(unwritten(scripts), ["b.gd:6: _exit_tree()"])
        scripts["a.gd"] += "func _exit_tree() -> void:\n\tpass\n"
        self.assertEqual(unwritten(scripts), [])


class Sounds(unittest.TestCase):
    def test_every_sound_test_waits_until_the_mixer_has_let_go(self):
        """One waited a fifth of a second instead. On a busy machine that is one frame, and two groups of ten failed on it."""
        tests = [p for p in (CLIENT / "audio/tests").glob("*.gd") if "quit(" in p.read_text("utf-8")]
        self.assertGreater(len(tests), 10)
        self.assertEqual([p.name for p in tests if "await Ears.let_go(self)" not in p.read_text("utf-8")], [])
