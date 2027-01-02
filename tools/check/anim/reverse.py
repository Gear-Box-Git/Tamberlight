#!/usr/bin/env python3
"""python tools/check/anim/reverse.py [folder, default client]

ANI-008 for what check.py cannot see: playback turned backwards by a script or a scene. Reverse play that is meant
says so on the same line: `# reverse: why` (`; reverse: why` in a scene or resource).
Exit 0: none unmarked. 1: faults, one line each. 2: nothing to read."""
import re
import sys
from pathlib import Path

CLIENT = Path(__file__).resolve().parents[3] / "client"
MARK = re.compile(r"[#;]\s*reverse:\s*\S")
NUMBER = r"-\s*\.?\d"

RULES = [
    ("play_backwards", re.compile(r"\bplay(?:_section)?(?:_with_markers)?_backwards\b")),
    ("ping-pong loop", re.compile(r"\bLOOP_PINGPONG\b|\bloop_mode[\"']?\]?\s*[:=]\s*2\b")),
    # Whatever follows the minus: these only ever set how fast something plays.
    ("negative playback speed", re.compile(
        r"\b(?:speed_scale|custom_speed|playback_speed|playback_default_speed)[\"']?\]?\s*(?:[-+*/]|:)?=(?!=)\s*-"
        r"|\bset_(?:speed_scale|custom_speed|playback_speed)\(\s*-")),
    ("negative TimeScale", re.compile(
        r"parameters/[^\n=\"']*scale[\"']?(?:\s*\]\s*=|\s*=|\s*,)\s*-"
        r"|\b\w*(?:TimeScale|time_scale)\w*\s*[*]?=(?!=)\s*-")),
    ("negative speed", re.compile(r"\b\w*(?i:speed)\w*[\"']?\]?(?:\s*:\s*\w+)?\s*(?:[-+*/]|:)?(?<![<>!=-])(?<!\+)=(?!=)\s*" + NUMBER)),
]
# Which argument of these calls is the speed.
CALLS = {"play": 2, "play_section": 4, "play_section_with_markers": 4}
CALL = re.compile(r"(?<![\w])(" + "|".join(CALLS) + r")\(")
STRING = r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"


def bare(text, comment):
    """The text with comments blanked, so that the places in it stay where they were."""
    return re.sub(STRING + "|" + re.escape(comment) + r"[^\n]*", lambda m: " " * len(m[0]) if m[0][0] == comment else m[0], text)


def arguments(text, start):
    """The arguments of the call whose bracket ends just before `start`, and where it closes."""
    out, depth, last = [], 0, start
    for m in re.finditer(STRING + r"|[()\[\]{},]", text[start:]):
        c, at = m[0], start + m.start()
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return out + [text[last:at].strip()], at
            depth -= 1
        elif c == "," and depth == 0:
            out.append(text[last:at].strip())
            last = at + 1
    return out, len(text)


def faults(text, suffix=".gd"):
    """[(line number, what, the line)] of every unmarked reverse in the text of a file."""
    code = bare(text, "#" if suffix == ".gd" else ";")
    lines = text.split("\n")
    found = [(m.start(), m.end(), what) for what, rule in RULES for m in rule.finditer(code)]
    for m in CALL.finditer(code):
        args, end = arguments(code, m.end())
        which = CALLS[m[1]]
        if len(args) > which and args[which].startswith("-"):
            found.append((m.start(), end, "negative speed given to %s()" % m[1]))
    out = {}
    for start, end, what in found:
        first, last = code.count("\n", 0, start), code.count("\n", 0, end)
        if not any(MARK.search(line) for line in lines[first:last + 1]):
            out.setdefault(first + 1, (what, lines[first].strip()))
    return [(n, *out[n]) for n in sorted(out)]


def files(folder):
    for path in sorted(Path(folder).rglob("*")):
        if ".godot" in path.parts or not path.is_file():
            continue
        # Of the import settings only a model's hold loops of animations; a sound's `loop_mode` means something else.
        if path.suffix in (".gd", ".tscn", ".tres") or path.name.endswith((".glb.import", ".gltf.import")):
            yield path


def main(argv):
    folder = Path(argv[0]) if argv else CLIENT
    read = list(files(folder))
    if not read:
        print("nothing checked: no scripts or scenes in %s" % folder)
        return 2
    bad = ["%s:%d: %s: %s" % (path, *f) for path in read for f in faults(path.read_text(errors="replace"), path.suffix)]
    print("\n".join(bad + ["%d files, %d unmarked reverse" % (len(read), len(bad))]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
