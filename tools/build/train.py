#!/usr/bin/env python3
"""Lands finished pull requests in groups. .github/workflows/train.yml runs it.

  train.py join [NUMBER...]        merges the open pull requests labelled `land` (or only these) on to main,
                                   and pushes the result to a branch of its own
  train.py landed BRANCH           the checks passed: main moves to that branch
  train.py failed BRANCH NUMBER... the checks failed: try half of them, or give the only one back

A pull request that does not merge cleanly is left out and told so. The line with the network version is
the one thing that may clash: it gets the next number.
"""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone

LABEL = "land"
MOST = 12
# What can make ships and people move otherwise. Then the long crowd test runs too, if not done for so many hours.
MOVES = ("crates/tl-sim/", "crates/tl-flight/", "crates/tl-server/")
LONG_REST = 4
VERSION = "crates/tl-core/src/msg.rs"
NUMBER = re.compile(r"pub const PROTOCOL: u32 = (\d+);")
CLASH = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)
REPO = os.environ.get("GITHUB_REPOSITORY", "")


def git(*args, check=True, say=None):
    return subprocess.run(["git", *args], check=check, input=say, capture_output=True, encoding="utf-8", errors="replace")


def api(path, *args):
    out = subprocess.run(["gh", "api", f"repos/{REPO}/{path}", *args], check=True, capture_output=True, encoding="utf-8").stdout
    return json.loads(out) if out.strip() else None


def one_version(text):
    """The text of msg.rs with the clash about the network version settled, or None if anything else clashes."""
    whole = []

    def settle(m):
        sides = [NUMBER.fullmatch(s.split("|||||||")[0].strip()) for s in m.groups()]
        if not all(sides):
            whole.append(m)
            return m[0]
        return f"pub const PROTOCOL: u32 = {max(int(s[1]) for s in sides) + 1};\n"

    text = CLASH.sub(settle, text)
    return None if whole else text


def version_at(commit):
    found = NUMBER.search(git("show", f"{commit}:{VERSION}").stdout)
    return int(found[1]) if found else 0


class Broken(Exception):
    """Git could not do its work, which says nothing about the pull request."""


def bring(head):
    """This clone lacks most files until something needs them. Git fetches what a merge needs by itself, but asks for the
    files of the merge before too, which only exist here, and then gets nothing: "not our ref". So fetch them first:
    what both sides changed, and what came or went, where git looks for renames."""
    wanted = set()
    for base in git("merge-base", "--all", "HEAD", head).stdout.split():
        sides = []
        for side in ("HEAD", head):
            lines = git("diff", "--raw", "--no-renames", "--no-abbrev", base, side).stdout.splitlines()
            sides.append({path: what.split() for what, _, path in (l.partition("\t") for l in lines)})
        for side in sides:
            for path, (_, _, old, new, how) in side.items():
                if how != "M" or all(path in s for s in sides):
                    wanted |= {old, new}
    # Nothing but zeros stands for no file.
    asked = "".join(f"{blob}\n" for blob in sorted(wanted) if blob.strip("0"))
    here = subprocess.run(["git", "cat-file", "--batch-check"], input=asked, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, capture_output=True, encoding="utf-8").stdout
    missing = "".join(l.split()[0] + "\n" for l in here.splitlines() if l.endswith(" missing"))
    if missing:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin", check=False, say=missing)


def merge(number, head, title):
    """None if it merged, or the files that clash. Nothing is left behind then. Broken if git failed with no clash at all."""
    old, ours, theirs = (version_at(at) for at in (git("merge-base", "HEAD", head).stdout.strip(), "HEAD", head))
    for _ in range(2):  # fetching can fail for a moment
        bring(head)
        done = git("merge", "--no-ff", "--no-edit", "-m", f"Merge #{number}: {title}", head, check=False)
        clashes = git("diff", "--name-only", "--diff-filter=U", check=False).stdout.split("\n")[:-1]
        if done.returncode == 0 or clashes:
            break
        print(f"#{number}: git failed without a clash:\n{done.stdout}{done.stderr}", flush=True)
        git("merge", "--abort", check=False)
        git("reset", "--hard", check=False)
    if done.returncode == 0:
        # Two that chose the same number do not clash, but they are two versions.
        if ours == theirs != old:
            with open(VERSION, encoding="utf-8") as f:
                text = f.read()
            with open(VERSION, "w", encoding="utf-8", newline="\n") as f:
                f.write(NUMBER.sub(f"pub const PROTOCOL: u32 = {ours + 1};", text))
            git("commit", "--amend", "--no-edit", VERSION)
        return None
    if not clashes:
        raise Broken
    if clashes == [VERSION]:
        with open(VERSION, encoding="utf-8") as f:
            text = one_version(f.read())
        if text:
            with open(VERSION, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            git("add", VERSION)
            git("commit", "--no-edit")
            return None
    print(f"#{number} clashes:\n{done.stdout}{done.stderr}", flush=True)
    git("merge", "--abort", check=False)
    return clashes


def say(**outputs):
    for name, value in outputs.items():
        print(f"{name}={value}")
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write(f"{name}={value}\n")


def give_back(number, why):
    api(f"issues/{number}/labels/{LABEL}", "-X", "DELETE")
    api(f"issues/{number}/comments", "-f", f"body={why} Add the label `{LABEL}` again when it is ready.")


def join(only):
    waiting = [p for p in api("pulls?state=open&per_page=100") if any(l["name"] == LABEL for l in p["labels"]) and not p["draft"]]
    waiting = [p for p in sorted(waiting, key=lambda p: p["number"]) if not only or p["number"] in only][:MOST]
    taken = []
    for p in waiting:
        n = p["number"]
        git("fetch", "origin", f"+refs/pull/{n}/head:refs/pull/{n}")
        if git("merge-base", "--is-ancestor", f"refs/pull/{n}", "HEAD", check=False).returncode == 0:
            continue  # landed a moment ago
        # GitHub does not let a workflow change workflows.
        if git("diff", "--name-only", f"origin/main...refs/pull/{n}", "--", ".github/workflows").stdout.strip():
            give_back(n, "This changes the checks themselves, so somebody has to merge it by hand.")
        else:
            try:
                clashes = merge(n, f"refs/pull/{n}", p["title"])
            except Broken:
                continue  # it keeps its label and comes along next time
            if clashes is None:
                taken.append(n)
                continue
            beside = ", ".join(f"#{t}" for t in taken)
            shown = ", ".join(f"`{f}`" for f in clashes[:10]) + (f" and {len(clashes) - 10} more" if len(clashes) > 10 else "")
            give_back(n, "This does not merge cleanly with `main`" + (f" and the changes landing beside it ({beside})" if beside else "") + f". Clashing: {shown}.")
    branch = f"train/{os.environ.get('GITHUB_RUN_ID', 'here')}"
    if taken:
        git("push", "origin", f"HEAD:refs/heads/{branch}")
    say(branch=branch if taken else "", numbers=" ".join(map(str, taken)))


def again(numbers=()):
    api("actions/workflows/train.yml/dispatches", "-f", "ref=main", "-f", f"inputs[only]={' '.join(numbers)}")


def lately(workflow):
    since = (datetime.now(timezone.utc) - timedelta(hours=LONG_REST)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return api(f"actions/workflows/{workflow}/runs?per_page=1&created=>{since}")["total_count"] > 0


def with_main(branch):
    """The checked group, joined with main if all that main gained meanwhile is how the checks run, or writing. The game is then
    exactly what was checked. Anything else has to go round again."""
    group = f"origin/{branch}"
    gained = git("diff", "--name-only", f"{group}...origin/main").stdout.split("\n")
    if any(f and not f.startswith(".github/") and not f.endswith(".md") and f != "tools/build/train.py" for f in gained):
        return group
    git("checkout", "--detach", group)
    who = ("-c", "user.name=tamberlight train", "-c", "user.email=github-actions[bot]@users.noreply.github.com")
    if git(*who, "merge", "--no-edit", "origin/main", check=False).returncode:
        git("merge", "--abort", check=False)
        return group
    return "HEAD"


def main():
    what, *rest = sys.argv[1:]
    if what == "join":
        join({int(n) for n in rest})
    elif what == "landed":
        # Refused if somebody else has changed main meanwhile. Then the same ones go round once more.
        gained = git("diff", "--name-only", "origin/main", f"origin/{rest[0]}").stdout.splitlines()
        moved = git("push", "origin", f"{with_main(rest[0])}:refs/heads/main", check=False).returncode == 0
        git("push", "origin", "--delete", rest[0], check=False)
        if moved:
            api("actions/workflows/ci.yml/dispatches", "-f", "ref=main")  # fills the caches
            if any(f.startswith(MOVES) for f in gained) and not lately("long-tests.yml"):
                api("actions/workflows/long-tests.yml/dispatches", "-f", "ref=main", "-f", "inputs[only]=crowd")
        again()
    elif what == "failed":
        branch, *numbers = rest
        git("push", "origin", "--delete", branch, check=False)
        if len(numbers) == 1:
            give_back(numbers[0], f"Its checks failed: https://github.com/{REPO}/actions/runs/{os.environ['GITHUB_RUN_ID']}.")
            again()
        else:
            again(numbers[: len(numbers) // 2])


if __name__ == "__main__":
    main()
