#!/usr/bin/env python3
"""For CI: can this change affect these checks?

  touches.py NAME...     for each name in AREAS, writes NAME=true for later steps if so

The change is what lies between the commit in $BASE and what is checked out. Without it, a pull request is compared
with main: GitHub checks it out as a merge commit, whose first parent is main. Anywhere else, and whenever that
cannot be read, the answer is yes.
"""
import os, subprocess, sys

CHECKS = ".github/workflows/ci.yml"  # the other workflows only start this one, or other things
BUILDS = ("crates/", "tools/build/", "Cargo", ".cargo/", ".gitattributes", CHECKS)
# What each part of ci.yml depends on, as the first letters of paths. train.py also uses this to find out whose fault it can be.
AREAS = {
    "workflows": (CHECKS,),
    # The tests read data/ and the files of every place, ship, weapon and animal, and some of the client's own.
    # One on each line, so that two who add one do not clash.
    "rust": (
        ".cargo/",
        ".gitattributes",
        CHECKS,
        "Cargo",
        "client/assets/",
        "client/places/rounds.json",
        "client/test/try_list.gd",
        "client/ui/model/ui_words.gd",
        "client/world/world.",
        "crates/",
        "data/",
        "rust-toolchain",
        "tests/",
        "tools/build/rust_tests.py",
        "tools/build/speech_model.py",
    ),
    "client": ("client/", "data/", *BUILDS),
    # Models, sounds and scripts behave the same on both systems, so for those Windows waits for main.
    "windows": ("client/boot/", "client/project.godot", "client/export_presets.cfg", "client/tamberlight.gdextension", *BUILDS),
    "art": ("art/", "tools/check/print/", "tools/build/art_tests.py", "client/assets/", "client/gear/", "data/", CHECKS),
}
AREAS["rust"] += ("client/world/stone.gdshader",)  # a test holds the drawn stones to the solid ones


def tell(what):
    """The last line of a check that failed. The merge train gets it too, for its comments: as an output of the step, because
    it cannot read the log of a job while the run goes on."""
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"failed={' '.join(what.split())}\n")
    return "failed: " + what


def main():
    base = os.environ.get("BASE")
    alone = os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
    files = None
    if base or alone:
        # Without looking for renames, a moved file counts in both places, and no file's text is fetched.
        got = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", base or "HEAD^1", "HEAD"], capture_output=True, encoding="utf-8")
        if got.returncode == 0:
            files = got.stdout.split("\0")
    for name in sys.argv[1:]:
        hits = ["everything"] if files is None else [f for f in files if f.startswith(AREAS[name])]
        print(f"{name}: these checks run, for {', '.join(hits[:5])}" if hits else f"{name}: nothing here can affect these checks")
        if hits and "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"{name}=true\n")


if __name__ == "__main__":
    main()
