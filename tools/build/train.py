#!/usr/bin/env python3
"""Lands finished pull requests in groups. .github/workflows/train.yml runs it.

  train.py join [NUMBER...]        merges the open pull requests labelled `land` (or only these) on to main,
                                   and pushes the result to a branch of its own
  train.py landed BRANCH           the checks passed: main moves to that branch
  train.py failed BRANCH NUMBER... the checks failed or ran out of time: give back the only one whose fault it can be,
                                   or mark those it can be
  train.py stop BRANCH NUMBER...   the same while other checks still run, which then end

Whose fault it can be follows from what each changes and which checks failed (AREAS in touches.py). Several get the
label `suspect N`, with N for how many they were. The others go round again without them, and the suspects by halves,
until the faulty one is alone. Labels keep this, because a waiting run is lost when the next one comes.

Whoever got the label `land` first goes first. One that others have pushed out by clashing PUSHED times gets the label
`first`: until it lands, and for HOLD minutes at most, whatever would clash with it waits. Anybody may give that label.

A pull request that does not merge cleanly, or whose own quick check is red, is left out and told so. Two things may clash: the line with the network
version, which gets the next number, and new functions that two have put in the same place, which are both kept.
"""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone

from touches import AREAS

LABEL = "land"
SUSPECT = re.compile(r"suspect (\d+)")
MOST = 12
FIRST = "first"
PUSHED = 3
HOLD = 90
CLASHES = "This does not merge cleanly"
QUICK = "budget"  # the job of ci.yml that every pull request runs at each push
# The long tests that run after something they can be affected by has landed, if not begun in the last so many hours:
# `crowd` for what makes ships and people move, `views` for what is drawn.
LONG = {"crowd": ("crates/tl-sim/", "crates/tl-flight/", "crates/tl-server/"), "views": ("client/",)}
LONG_REST = 4
# How checks run, which is no part of the game. Such changes are merged by hand with checks of their own.
OWN = tuple(f"tools/build/{f}.py" for f in ("train", "test_train", "touches", "build", "rust_tests", "art_tests"))
# No crate of the game uses the installer, and its workflow can only be merged by hand.
APART_FROM_GAME = (".github/", "crates/tl-update/")
RULES = (".github/workflows/train.yml", ".github/workflows/ci.yml")
VERSION = "crates/tl-core/src/msg.rs"
NUMBER = re.compile(r"pub const PROTOCOL: u32 = (\d+);")
CLASH = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)
# The same with what was there before, as `merge.conflictStyle=diff3` writes it.
ADDED = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^\|{7}[^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)
DEFINES = re.compile(r"^\s*(?:(?:pub(?:\([^)]*\))?|static|async|const|unsafe)\s+)*(?:def|func|fn|class|struct|enum|trait|mod)\s+(\w+)", re.M)
APART = {".py": "\n\n", ".gd": "\n\n", ".rs": "\n"}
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


def both_new(text, apart):
    """The text with every clash settled where both sides only added functions or the like, none of the same name. Or None.
    What both changed stays a clash: they may have mended the same fault in two ways."""
    whole = []

    def settle(m):
        ours, before, theirs = m.groups()
        names = [set(DEFINES.findall(side)) for side in (ours, theirs)]
        if before.strip() or not all(names) or names[0] & names[1]:
            whole.append(m)
            return m[0]
        bare = not ours.endswith("\n\n") and not theirs.startswith("\n")
        return ours + (apart if bare else "") + theirs

    text = ADDED.sub(settle, text)
    return None if whole or CLASH.search(text) else text


def settled(path):
    """Settles the clashes in a file if that can be done without understanding it, and says whether."""
    kind = os.path.splitext(path)[1]
    if path != VERSION and kind not in APART or not os.path.exists(path):
        return False
    if not re.search(r" 1\t", git("ls-files", "--unmerged", "--", path).stdout):
        return False  # both made this file, so these are two things of one name, whatever git puts together
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = CLASH.search(text) and (path == VERSION and one_version(text) or kind in APART and both_new(text, APART[kind]))
    if not text:
        return False
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def version_at(commit):
    found = NUMBER.search(git("show", f"{commit}:{VERSION}").stdout)
    return int(found[1]) if found else 0


class Broken(Exception):
    """Git could not do its work, which says nothing about the pull request."""


def bring(head):
    """This clone lacks most files until something needs them. Git fetches what a merge needs by itself, but asks for the
    files of the merge before too, which only exist here, and then gets nothing: "not our ref". So fetch them first:
    what both sides changed, what came or went, where git looks for renames, and what is written out here."""
    wanted = set()
    for base in git("merge-base", "--all", "HEAD", head).stdout.split():
        sides = []
        for side in ("HEAD", head):
            lines = git("diff", "--raw", "--no-renames", "--no-abbrev", base, side).stdout.splitlines()
            sides.append({path: what.split() for what, _, path in (l.partition("\t") for l in lines)})
        for side in sides:
            for path, (_, _, old, new, how) in side.items():
                if how != "M" or all(path in s for s in sides) or os.path.exists(path):
                    wanted |= {old, new}
    # Nothing but zeros stands for no file. One at a time, because older versions of git give up at the first that is missing.
    here = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
    missing = [b for b in sorted(wanted) if b.strip("0") and subprocess.run(["git", "cat-file", "-e", b], env=here, capture_output=True).returncode]
    if missing:
        git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin", check=False, say="".join(f"{b}\n" for b in missing))


def merge(number, head, title):
    """None if it merged, or the files that clash. Nothing is left behind then. Broken if git failed with no clash at all."""
    old, ours, theirs = (version_at(at) for at in (git("merge-base", "HEAD", head).stdout.strip(), "HEAD", head))
    for _ in range(2):  # fetching can fail for a moment
        bring(head)
        done = git("-c", "merge.conflictStyle=diff3", "merge", "--no-ff", "--no-edit", "-m", f"Merge #{number}: {title}", head, check=False)
        clashes = git("diff", "--name-only", "--diff-filter=U", check=False).stdout.split("\n")[:-1]
        if done.returncode == 0 or clashes:
            break
        print(f"#{number}: git failed without a clash:\n{done.stdout}{done.stderr}", flush=True)
        git("merge", "--abort", check=False)
        git("reset", "--hard", check=False)
    if clashes and all([settled(c) for c in clashes]):
        git("add", "--sparse", *clashes)  # most of them lie outside what is written out here
        git("commit", "--no-edit")
        print(f"#{number}: kept what both added in {', '.join(clashes)}")
    elif clashes:
        print(f"#{number} clashes:\n{done.stdout}{done.stderr}", flush=True)
        git("merge", "--abort", check=False)
        return clashes
    elif done.returncode:
        raise Broken
    # Two that chose the same number do not clash, but they are two versions.
    if ours == theirs != old:
        with open(VERSION, encoding="utf-8") as f:
            text = f.read()
        with open(VERSION, "w", encoding="utf-8", newline="\n") as f:
            f.write(NUMBER.sub(f"pub const PROTOCOL: u32 = {ours + 1};", text))
        git("commit", "--amend", "--no-edit", VERSION)
    return None


def say(**outputs):
    for name, value in outputs.items():
        print(f"{name}={value}")
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write(f"{name}={value}\n")


def suspicion(pull):
    """How many it was among when a group failed through one of them, or None."""
    return next((int(m[1]) for m in (SUSPECT.fullmatch(l["name"]) for l in pull["labels"]) if m), None)


def unlabel(number, *names):
    for name in names:
        subprocess.run(["gh", "api", f"repos/{REPO}/issues/{number}/labels/{name.replace(' ', '%20')}", "-X", "DELETE"], capture_output=True)


def clear(number):
    """Takes off whatever says that it is a suspect, and returns that."""
    was = [l["name"] for l in api(f"issues/{number}/labels") if SUSPECT.fullmatch(l["name"])]
    unlabel(number, *was)
    return was


def give_back(number, why):
    api(f"issues/{number}/labels/{LABEL}", "-X", "DELETE")
    clear(number)
    api(f"issues/{number}/comments", "-f", f"body={why} Add the label `{LABEL}` again when it is ready.")


def red(head):
    """Whether the quick checks of this commit failed when last run. Those that still run, or that a label skipped, say nothing."""
    runs = [r for r in api(f"commits/{head}/check-runs?check_name={QUICK}&per_page=100")["check_runs"] if r["conclusion"] in ("success", "failure")]
    return bool(runs) and max(runs, key=lambda r: r["started_at"])["conclusion"] == "failure"


def choose(waiting, turn):
    """Who goes together: everybody who is no suspect, or half of the suspects from the smallest group. They take turns."""
    fresh = [p for p in waiting if suspicion(p) is None]
    suspects = [p for p in waiting if suspicion(p) is not None]
    if fresh and (not suspects or turn % 2 == 0):
        return fresh
    least = min(map(suspicion, suspects), default=0)
    suspects = [p for p in suspects if suspicion(p) == least]
    return suspects[: max(1, len(suspects) // 2)]


def since(number, label):
    """The times at which it got this label, as texts that sort."""
    return sorted(e["created_at"] for e in api(f"issues/{number}/events?per_page=100") if e["event"] == "labeled" and e["label"]["name"] == label)


def reserved(pulls):
    """The one that the others must not push out, or None. Whether it is ready itself does not matter."""
    for p in pulls:
        if any(l["name"] == FIRST for l in p["labels"]):
            if since(p["number"], FIRST)[-1:] > [(datetime.now(timezone.utc) - timedelta(minutes=HOLD)).strftime("%Y-%m-%dT%H:%M:%SZ")]:
                return p
            unlabel(p["number"], FIRST)  # the others have waited long enough
    return None


def clashes_of(p):
    """What would clash if this were merged now. Changes nothing."""
    at = git("rev-parse", "HEAD").stdout.strip()
    try:
        return set(merge(p["number"], f"refs/pull/{p['number']}", p["title"]) or ())
    except Broken:
        return set()
    finally:
        git("reset", "--hard", at)


def sweep():
    """Deletes what cancelled runs left behind. Only one runs at a time, so at the start no branch is in use."""
    left = git("for-each-ref", "--format=%(refname:lstrip=3)", "refs/remotes/origin/train/").stdout.split()
    if left:
        git("push", "origin", "--delete", *left, check=False)


def old_rules():
    """Whether this run does not follow main's own workflows. GitHub takes them from when the run was asked for, and for a
    label from the pull request, which can be hours old. They would call main's scripts in a way that is gone."""
    run = os.environ.get("GITHUB_WORKFLOW_SHA")
    if not run:
        return False
    git("fetch", "origin", "--no-tags", "--filter=blob:none", run, check=False)
    return any(git("rev-parse", "--verify", "-q", f"{run}:{f}", check=False).stdout != git("rev-parse", f"HEAD:{f}").stdout for f in RULES)


def join(only):
    if old_rules():
        print("This run has other workflows than main, so a new one starts.")
        again(only)
        return say(branch="", numbers="", base="")
    sweep()
    pulls = api("pulls?state=open&per_page=100")
    first = None if only else reserved(pulls)  # whoever names a group means all of it
    waiting = [p for p in pulls if any(l["name"] == LABEL for l in p["labels"]) and not p["draft"]]
    waiting = sorted(waiting, key=lambda p: (p is not first, since(p["number"], LABEL)[:1], p["number"]))
    waiting = [p for p in waiting if p["number"] in only] if only else choose(waiting, int(os.environ.get("GITHUB_RUN_NUMBER", 0)))
    taken, back, base = [], [], git("rev-parse", "HEAD").stdout.strip()
    if first:
        git("fetch", "origin", f"+refs/pull/{first['number']}/head:refs/pull/{first['number']}")
        known = clashes_of(first)
    for p in waiting:
        if len(taken) == MOST:
            break
        n = p["number"]
        git("fetch", "origin", f"+refs/pull/{n}/head:refs/pull/{n}")
        if git("merge-base", "--is-ancestor", f"refs/pull/{n}", "HEAD", check=False).returncode == 0:
            continue  # landed a moment ago
        # GitHub does not let a workflow change workflows.
        if git("diff", "--name-only", f"origin/main...refs/pull/{n}", "--", ".github/workflows").stdout.strip():
            give_back(n, "This changes the checks themselves, so somebody has to merge it by hand.")
            back.append(n)
        elif red(p["head"]["sha"]):
            give_back(n, f"Its own quick check `{QUICK}` is red, and would stop everything that lands beside it. Push a mend, or the newest `main` if it is not yours.")
            back.append(n)
        else:
            before = git("rev-parse", "HEAD").stdout.strip()
            try:
                clashes = merge(n, f"refs/pull/{n}", p["title"])
            except Broken:
                continue  # it keeps its label and comes along next time
            if clashes is None and first and first["number"] not in (n, *taken) and (more := clashes_of(first) - known):
                print(f"#{n} waits for #{first['number']}, with which it clashes in {', '.join(sorted(more))}")
                git("reset", "--hard", before)
                continue
            if clashes is None:
                taken.append(n)
                continue
            back.append(n)
            beside = ", ".join(f"#{t}" for t in taken)
            shown = ", ".join(f"`{f}`" for f in clashes[:10]) + (f" and {len(clashes) - 10} more" if len(clashes) > 10 else "")
            give_back(n, f"{CLASHES} with `main`" + (f" and the changes landing beside it ({beside})" if beside else "") + f". Clashing: {shown}.")
            if not first and sum(c["body"].startswith(CLASHES) for c in api(f"issues/{n}/comments?per_page=100")) >= PUSHED:
                api(f"issues/{n}/labels", "-f", f"labels[]={FIRST}")
                first = p  # one at a time
                known = clashes_of(p)
    branch = f"train/{os.environ.get('GITHUB_RUN_ID', 'here')}"
    if taken:
        git("push", "origin", f"HEAD:refs/heads/{branch}")
    elif back:
        again()  # those that did not get a turn
    say(branch=branch if taken else "", numbers=" ".join(map(str, taken)), base=base)


def again(only=()):
    api("actions/workflows/train.yml/dispatches", "-f", "ref=main", *(("-f", f"inputs[only]={' '.join(map(str, sorted(only)))}") if only else ()))


def wake():
    """Somebody has given the label. A run that waits will see it, and one that has begun may have looked too early."""
    runs = api("actions/workflows/train.yml/runs?event=workflow_dispatch&per_page=20")["workflow_runs"]
    if any(r["status"] in ("queued", "pending", "waiting", "requested") for r in runs):
        return print("A group waits already, and takes this along if it can.")
    again()


def area(job):
    """What in AREAS a job of ci.yml depends on, from its name, such as `check / client (windows-latest, still)`."""
    name = job.removeprefix("check / ").partition(" ")[0]
    return AREAS.get(name, ("",))  # one that is not there weighs everything


def blame(jobs, changed):
    """Which pull requests can have made these jobs fail. `changed` has the files of each."""
    areas = [area(j) for j in jobs]
    could = [n for n, files in changed.items() if any(f.startswith(a) for a in areas for f in files)]
    return could or list(changed)


def culprits(jobs):
    """The jobs that failed. One that ran out of time counts as cancelled, but so do those that ended because another failed."""
    jobs = [j for j in jobs if j["name"].startswith("check / ") and not j["name"].startswith("check / stop")]
    return [j for j in jobs if j["conclusion"] == "failure"] or [j for j in jobs if j["conclusion"] not in ("success", "skipped", None)]


def failed(numbers):
    run = f"actions/runs/{os.environ['GITHUB_RUN_ID']}"
    jobs = culprits(api(f"{run}/jobs?per_page=100")["jobs"])
    what = os.environ.get("FAILED", "")  # which test, from the job itself
    what = f"\n\n```\n{what[:1000]}\n```\n\n" if what else " "
    jobs = [j["name"] for j in jobs]
    changed = {}
    for n in numbers:
        git("fetch", "origin", f"+refs/pull/{n}/head:refs/pull/{n}")
        changed[n] = git("diff", "--name-only", "--no-renames", f"origin/main...refs/pull/{n}").stdout.splitlines()
    suspects = blame(jobs, changed)
    print(f"{', '.join(jobs)} failed. It can be {' '.join(suspects)} of {' '.join(numbers)}.")
    if len(suspects) == 1:
        beside = f" beside {', '.join(f'#{n}' for n in numbers if n not in suspects)}, which can't affect them," if len(numbers) > 1 else ""
        give_back(suspects[0], f"Its checks{beside} failed or ran out of time: {', '.join(jobs)}.{what}See https://github.com/{REPO}/{run}.")
    else:
        for n in suspects:
            if not clear(n):  # once is enough
                api(f"issues/{n}/comments", "-f", f"body=The group of {', '.join(f'#{m}' for m in numbers)} failed: {', '.join(jobs)}.{what}This can be the fault of {', '.join(f'#{m}' for m in suspects)}. They go round again in halves until it is found. If it is yours, take the label `{LABEL}` off and mend it. See https://github.com/{REPO}/{run}.")
            api(f"issues/{n}/labels", "-f", f"labels[]=suspect {len(suspects)}")


def lately(job):
    """Whether this long test has begun lately. A run of only another one skipped it."""
    since = (datetime.now(timezone.utc) - timedelta(hours=LONG_REST)).strftime("%Y-%m-%dT%H:%M:%SZ")
    runs = api(f"actions/workflows/long-tests.yml/runs?per_page=100&created=>{since}")["workflow_runs"]
    return any(r["display_title"] in ("long tests", f"long tests: only {job}") for r in runs)


def with_main(branch):
    """The checked group, joined with main if all that main gained meanwhile is how the checks run, the installer, or
    writing. The game is then
    exactly what was checked. Anything else has to go round again."""
    group = f"origin/{branch}"
    gained = git("diff", "--name-only", f"{group}...origin/main").stdout.split("\n")
    if any(f and not f.startswith(APART_FROM_GAME) and not f.endswith(".md") and f not in OWN for f in gained):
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
    elif what == "wake":
        wake()
    elif what == "landed":
        # Refused if somebody else has changed main meanwhile. Then the same ones go round once more.
        gained = git("diff", "--name-only", "origin/main", f"origin/{rest[0]}").stdout.splitlines()
        moved = git("push", "origin", f"{with_main(rest[0])}:refs/heads/main", check=False).returncode == 0
        git("push", "origin", "--delete", rest[0], check=False)
        if moved:
            api("actions/workflows/ci.yml/dispatches", "-f", "ref=main", "-F", "inputs[landed]=true")  # fills the caches, and runs what only Windows does
            for job, of in LONG.items():
                if any(f.startswith(of) for f in gained) and not lately(job):
                    api("actions/workflows/long-tests.yml/dispatches", "-f", "ref=main", "-f", f"inputs[only]={job}")
        again()
    elif what in ("failed", "stop"):
        branch, *numbers = rest
        git("push", "origin", "--delete", branch, check=False)
        failed(numbers)
        again()
        if what == "stop":
            api(f"actions/runs/{os.environ['GITHUB_RUN_ID']}/cancel", "-X", "POST")


if __name__ == "__main__":
    main()
