#!/usr/bin/env python3
"""For CI: does this pull request change a file whose path starts with one of the arguments?

  touches.py NAME PREFIX...     writes NAME=true for later steps if so

GitHub checks out a pull request as a merge commit, so its first parent is main. Anywhere else, and
whenever that cannot be read, or ALL is set, the answer is yes.
"""
import os, subprocess, sys

name, *prefixes = sys.argv[1:]
yes = True
if os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and not os.environ.get("ALL"):
    # Without looking for renames, a moved file counts in both places, and no file's text is fetched.
    got = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", "HEAD^1", "HEAD"], capture_output=True, encoding="utf-8")
    if got.returncode == 0:
        hits = [f for f in got.stdout.split("\0") if f.startswith(tuple(prefixes))]
        print("\n".join(hits[:20]))
        yes = bool(hits)
print(f"{name}: these checks run" if yes else f"{name}: nothing here can affect these checks")
if yes and "GITHUB_OUTPUT" in os.environ:
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"{name}=true\n")
