# Test coverage list (QAT-001) and ticked boxes (rule 5)

Python 3 only, nothing to install. From the repository root:

    python3 tools/check/coverage/coverage.py
    python3 tools/check/coverage/ticks.py
    python3 -m unittest discover -s tools/check/coverage

Exit code: 0, fine; 1, something is untested or has no evidence; 2, wrong use.

**`coverage.py`** lists every `.ron` file in `data/ships` and `data/jobs`, and every `door_*`, `seat_*`, `ladder_*`, `lift_*`, `bay_*` and `term_*` node in each `.glb` under `client/assets/`. If a `.ron` file is a map, each key counts instead; if a list, each `id: "..."`. Drives, clients, sites and spots are facts about those, so they are left out. An unreadable file fails the check.

Say what tests each item in `covered.json`. Copy the item names from the tool's output; `*` works as a wildcard:

    {
      "ship:tern": ["crates/tl-flight/tests/tern.rs"],
      "door:ships/tern.glb#*": ["tests/doors.rs::every_door_opens"]
    }

Text after `::` must appear in the file. Use a wildcard only when the test itself loops over everything it covers, because new items are then accepted without anyone looking. In a pattern, `[` starts a character set; write `[[]` for a real one.

**`ticks.py`** wants a markdown link on every `[x]` line in `docs/REQUIREMENTS.md` (or on an indented line below it), relative to `docs/` or starting with `/` for the repository root. It must lead to a picture, a file in a `tests` folder, or a file with a Rust, Python or GDScript test in it. Web addresses do not count. Evidence may also be written ``_Test:_ `test_name` in `path` `` or ``_Evidence:_ `path`: `test_name` ``, with paths from the repository root; then every named file and test must exist.

**What these cannot see:** whether a test passes, or really tests the item; whether a linked picture shows the right thing. Menus, saves and transactions are also part of QAT-001 but have no data to list them from yet, so they are not checked. Nor are `.gltf` files, or usable parts that are not named by the convention.
