"""Finds things the game can say or do that the player's side has no words or no code for.

    python3 tools/check/words/words.py

Reads the source only, so it needs neither the game nor Godot. What is wrong today is in `known.json`,
each with a reason. Anything new fails the check, and so does a known fault that has gone: take it out.
"""

import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Seen in the world as it happens, so it needs no words.
SEEN = {"PointChanged", "Seated", "LeftSeat", "CrateStrapped"}
# The interface works these out from other numbers.
OWN_WAY = {"low_fuel": "v[\"fuel\"] < 0.15", "stall": "stalling"}
QUOTED = re.compile(r'"([^"]*)"')


def enum(text, name):
    """The names of an enum's variants in Rust source."""
    body = text.split(f"pub enum {name} {{", 1)[1].split("\n}", 1)[0]
    body = re.sub(r"//.*", "", body)
    return re.findall(r"^    ([A-Z]\w*)", body, re.M)


def block(text, start):
    """GDScript from the line that starts a constant or function to the next line at its own depth."""
    lines = text[text.index(start):].split("\n")
    depth = len(lines[0]) - len(lines[0].lstrip())
    out = [lines[0]]
    for line in lines[1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= depth and line.strip()[0] not in "})]":
            break
        out.append(line)
    return "\n".join(out)


def scripts(root):
    for p in sorted((root / "client").rglob("*.gd")):
        if "tests" not in p.parts and "lab" not in p.parts and p.name != "ui_demo.gd":
            yield p, p.read_text(encoding="utf-8")


def dead_keys(root, sources):
    """Actions a player can bind that no script ever looks at."""
    actions = (root / "client/ui/input/ui_actions.gd").read_text(encoding="utf-8")
    ids = re.findall(r'^\t"(\w+)": \[', block(actions, "const ALL := {"), re.M)
    read = set()
    for p, text in sources:
        for call in re.findall(r"(?:strength|is_action\w*|pressed\.call|_trigger)\(([^\n]*)", text):
            read.update(QUOTED.findall(call))
        if p.name == "ui_controls.gd":
            for names in re.findall(r'^\t\t("\w+"(?:, "\w+")*):', block(text, "func _pressed("), re.M):
                read.update(QUOTED.findall(names))
        if p.name == "block_keys.gd":  # one key for each thing that takes power, asked for by that list
            read.update(QUOTED.findall(block(text, "const KEYS := {")))
    return [i for i in ids if i not in read]


def check(root):
    """Every fault as "kind: thing"."""
    read = lambda p: (root / p).read_text(encoding="utf-8")
    msg = read("crates/tl-core/src/msg.rs")
    words = read("client/ui/model/ui_words.gd")
    link = read("client/ui/model/game_link.gd")
    game = read("crates/tl-client/src/game.rs")
    sources = list(scripts(root))
    out = []

    sentences = dict(re.findall(r'^\t"(\w+)": "([^"]+)"', block(words, "const REFUSALS := {"), re.M))
    out += [f"refusal without words: {r}" for r in enum(msg, "Refusal") if not sentences.get(r)]

    heard = set(re.findall(r'^\t\t"(\w+)":', block(link, "func on_event("), re.M))
    # The core turns a guide line into speech, and shop news into its own shapes.
    if "self.jobs.speech(line)" in game and "Speech" in heard:
        heard.add("Guide")
    if "self.deals.hear(&news)" in game:
        heard.add("Deal")
    # Some news never becomes a line of words: the core takes it in, or a script shows or sounds it.
    core = "".join(p.read_text(encoding="utf-8").split("#[cfg(test)]")[0] for p in sorted((root / "crates/tl-client/src").rglob("*.rs")))
    for names in re.findall(r"ToClient::Event\(GameEvent::(\w+)|^ +GameEvent::(\w+)[^=\n]*=>|let GameEvent::(\w+)", core, re.M):
        heard.update(names)
    for _, text in sources:
        heard.update(re.findall(r'^\t+"([A-Z]\w+)"(?: when [^\n]*)?:', text, re.M))
    out += [f"news nobody reads out: {e}" for e in enum(msg, "GameEvent") if e not in heard | SEEN]

    tower = block(words, "const TOWER := {")
    for station in re.findall(r'^\t"(\w+)": \{', tower, re.M):
        said = dict(re.findall(r'^\t\t"(\w+)": "([^"]+)"', block(tower, f'\t"{station}": {{'), re.M))
        out += [f"tower line without words: {station} {t}" for t in enum(msg, "TowerLine") if not said.get(t)]
        out += [f"words that are never said: {station} {t}" for t in said if t not in enum(msg, "TowerLine")]
    server = "".join(p.read_text(encoding="utf-8") for d in ("tl-server", "tl-jobs", "tl-sim") for p in sorted((root / "crates" / d / "src").rglob("*.rs")))
    code = re.sub(r"TowerLine::\w+(?: \{[^}]*\})? =>.*", "", server)
    out += [f"tower line never sent: {t}" for t in enum(msg, "TowerLine") if not re.search(rf"TowerLine::{t}\b", code)]

    lines = {}
    for p in sorted((root / "data/dialogue").glob("*.ron")):
        lines.update(re.findall(r'id: "([^"]+)".*?text: "((?:[^"\\]|\\.)*)"', p.read_text(encoding="utf-8"), re.S))
    for p in sorted((root / "data/jobs").rglob("*.ron")):
        text = p.read_text(encoding="utf-8")
        out += [f"guide line without words: {p.stem} {i}" for i in re.findall(r'say: (?:Some\()?"([^"]+)"', text) if not lines.get(i)]
        out += [f"step without a hint: {p.stem} {t}" for t, h in re.findall(r'title: "([^"]+)",\s*hint: "([^"]*)"', text) if not h]

    out += [f"key that does nothing: {i}" for i in dead_keys(root, sources)]

    # What goes wrong with a ship, and whether the interface is ever given it.
    pilot = read("crates/tl-client/src/pilot.rs").split("#[cfg(test)]")[0]
    state = read("crates/tl-flight/src/state.rs")
    warnings = read("client/ui/hud/warnings.gd")
    for name in ("Faults", "Warnings"):
        fields = re.findall(r"^    pub (\w+):", state.split(f"pub struct {name} {{", 1)[1].split("\n}", 1)[0], re.M)
        out += [f"ship trouble never shown: {f}" for f in fields if not re.search(rf"\.{f}\b", pilot) and OWN_WAY.get(f, "\0") not in warnings]
    if not re.search(r'"hull"', warnings):
        out.append("ship trouble never shown: hull")

    hands = read("client/boot/hands.gd")
    kinds = re.findall(r'^\t\t"(\w+)"', block(hands, "func _point_words("), re.M)
    # Counters, beds, the firing range and prison work get their words from the fight's own files.
    fight = read("client/fight/fight_words.gd")
    worded = tuple(re.findall(r'"(\w+)": ', block(fight, "const SHELVES := {") + block(fight, "const LABOUR := {") + block(fight, "const RANGE := {")))
    if 'name.begins_with("bed_")' in read("client/fight/fight.gd"):
        worded += ("bed_",)
    # A prompt of its own, such as the stylist's.
    worded += tuple(re.findall(r'^\t\t"terminal" when p\["name"\] == "(\w+)":', hands, re.M))
    placed = read("crates/tl-sim/src/scene.rs")
    for name in sorted(set(re.findall(r'file!\("(\w+)"\)', placed))):
        text = read(f"client/assets/places/{name}.ron").split("points: [", 1)[-1].split("\n    ],", 1)[0]
        points = re.findall(r'\(name: "(\w+)", kind: "(\w+)", at', text)
        dead = {re.sub(r"_?\d+$", "", n) for n, k in points if not n.startswith(worded) and (k not in kinds or k == "terminal" and not n.startswith(("term_jobs", "term_shop", "term_port", "term_fuel", "term_ship", "term_call", "term_base", "term_bench")))}
        out += [f"thing to use without a prompt: {name} {n}" for n in sorted(dead)]
    return out


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--root", type=Path, default=HERE.parents[2])
    a.add_argument("--known", type=Path, default=HERE / "known.json")
    a = a.parse_args(argv)
    known = json.loads(a.known.read_text(encoding="utf-8"))
    found = check(a.root)
    new = [f for f in found if f not in known]
    gone = [k for k in known if k not in found]
    for f in new:
        print("NEW    ", f)
    for k in gone:
        print("FIXED  ", k, "(take it out of known.json)")
    print(f"{len(found)} faults, {len(new)} new, {len(gone)} fixed but still listed")
    return 1 if new or gone else 0


if __name__ == "__main__":
    sys.exit(main())
