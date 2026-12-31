#!/usr/bin/env python3
"""For CI: does this pull request change a file whose path starts with one of the arguments?

GitHub checks out a pull request as a merge commit, so its first parent is main. Anywhere else, and
whenever that cannot be read, the answer is yes.
"""
import os, subprocess, sys

yes = True
if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
    got = subprocess.run(["git", "diff", "--name-only", "-z", "HEAD^1", "HEAD"], capture_output=True, encoding="utf-8")
    if got.returncode == 0:
        hits = [f for f in got.stdout.split("\0") if f.startswith(tuple(sys.argv[1:]))]
        print("\n".join(hits[:20]))
        yes = bool(hits)
print("these checks run" if yes else "nothing here can affect these checks")
if yes and "GITHUB_OUTPUT" in os.environ:
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write("yes=true\n")
