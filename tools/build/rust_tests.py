#!/usr/bin/env python3
"""Runs the workspace's Rust tests like `cargo test --workspace`, but several test programs at a time.

  rust_tests.py                         everything
  rust_tests.py --only tl-bots          these packages' tests
  rust_tests.py --only tl-bots --part 1/2   one of two shares of them, that take about as long as each other
  rust_tests.py --except tl-bots        everything else, and the examples in the documentation

It builds only what it runs: the test programs of tl-bots take longer to build than all the others.
With STOP_EARLY set, as in the merge train, nothing more starts after the first failure.
"""
import argparse, itertools, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import speech_model
from touches import tell

ROOT = Path(__file__).resolve().parents[2]
# These hold a real server to real seconds, so nothing else may run beside them.
ALONE = {("tl-bots", "nonsense"), ("tl-server", "online"), ("tl-server", "battle")}
# Seconds after which a test program hangs. The longest take 480 on most machines, but some of GitHub's are half as
# fast as others: 600 once stopped one that was only slow.
LONGEST = 1500
# Seconds that the long ones take on a machine of GitHub's, to share them out fairly. The others take about REST.
TAKES = {
    "tl-bots": {"server": 366, "fleet": 205, "previews": 132, "fortune": 123, "careless": 120, "nonsense": 290, "walk": 94, "trip": 82, "scramble": 73},
    "tl-server": {"mine": 361, "online": 270, "calls": 233, "together": 177, "outpost_visit": 171, "fight": 132, "eva": 131, "stories": 122,
                  "tactics": 120, "battle": 96, "store": 94, "open_ground": 73, "old_saves": 73, "making": 72, "game": 71, "cluster": 70},
}
REST = 30


def share_of(names, takes, part):
    """The names for the k-th of n machines: the longest first, each to whoever has least to do."""
    k, n = map(int, part.split("/"))
    assert 1 <= k <= n, part
    shares = [[0, []] for _ in range(n)]
    for name in sorted(names, key=lambda x: (-takes.get(x, REST), x)):
        least = min(shares, key=lambda s: s[0])
        least[0] += takes.get(name, REST)
        least[1].append(name)
    return shares[k - 1][1]


def targets(package, part):
    """What to tell cargo for one share of a package's tests. Whatever is not in /tests belongs to the first."""
    about = json.loads(subprocess.check_output(["cargo", "metadata", "--no-deps", "--format-version=1"], cwd=ROOT, encoding="utf-8"))
    found = next(p["targets"] for p in about["packages"] if p["name"] == package)
    mine = share_of([t["name"] for t in found if t["kind"] == ["test"]], TAKES.get(package, {}), part)
    return [*(["--lib", "--bins"] if part.startswith("1/") else []), *(f"--test={t}" for t in mine)]


def programs(which):
    build = subprocess.run(["cargo", "test", *which, "--no-run", "--message-format=json-render-diagnostics"], cwd=ROOT, stdout=subprocess.PIPE, encoding="utf-8")
    if build.returncode:
        sys.exit(build.returncode)
    names = json.loads(subprocess.check_output(["cargo", "metadata", "--no-deps", "--format-version=1"], cwd=ROOT, encoding="utf-8"))
    names = {p["id"]: p["name"] for p in names["packages"]}
    for line in build.stdout.splitlines():
        m = json.loads(line) if line.startswith("{") else {}
        if m.get("reason") == "compiler-artifact" and m.get("executable") and m["profile"]["test"]:
            yield names[m["package_id"]], m["target"]["name"], m["executable"], Path(m["manifest_path"]).parent


def run(package, name, program, folder):
    start = time.monotonic()
    env = dict(os.environ, CARGO_MANIFEST_DIR=str(folder))
    try:
        got = subprocess.run([program], cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=LONGEST)
    except subprocess.TimeoutExpired as e:
        text = e.output or b""
        text = text if isinstance(text, str) else text.decode("utf-8", "replace")
        # It names a test when it has run for a minute, and again when it is done.
        slow = [t for t in re.findall(r"^test (\S+) has been running for over", text, re.M) if not re.search(rf"^test {re.escape(t)} \.\.\. ", text, re.M)]
        name += f" (stopped after {LONGEST} s, still in {' '.join(slow) or 'no test it named'})"
        got = subprocess.CompletedProcess([program], 1, text)
    return f"{package} {name}", got, time.monotonic() - start


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="+")
    p.add_argument("--except", nargs="+", dest="without", default=[])
    p.add_argument("--part")
    p.add_argument("--at-once", type=int, default=3)
    a = p.parse_args()
    if a.part and len(a.only or []) != 1:
        p.error("--part needs --only with one package")
    todo = list(programs([f"--package={o}" for o in a.only] + (targets(a.only[0], a.part) if a.part else []) if a.only else ["--workspace", *(f"--exclude={w}" for w in a.without)]))
    # Those in /tests belong to tl-bots, and run only if its Cargo.toml names them, which a merge can lose.
    if "tl-bots" in (a.only or ["tl-bots"]) and "tl-bots" not in a.without:
        # Every share looks at the whole list.
        listed = {t.removeprefix("--test=") for k in (1, 2) for t in targets("tl-bots", f"{k}/2")}
        lost = {f.stem for f in ROOT.glob("tests/*.rs")} - listed
        if lost:
            sys.exit(f"tests/ has {', '.join(sorted(lost))}, which no Cargo.toml lists")
    if any(t[0] == "tl-speech" for t in todo):
        speech_model.fetch()
    failed, passed = [], 0
    # Those of the server take longest, and most faults show in the others.
    together = sorted((t for t in todo if t[:2] not in ALONE), key=lambda t: t[0] == "tl-server")
    alone = [t for t in todo if t[:2] in ALONE]
    with ThreadPoolExecutor(a.at_once) as pool:
        first = (each.result() for each in as_completed([pool.submit(run, *t) for t in together]))
        for name, got, took in itertools.chain(first, (run(*t) for t in alone)):
            lines = got.stdout.splitlines()
            passed += sum(l.startswith("test ") and l.endswith("... ok") for l in lines)
            if got.returncode:
                name += "".join(" " + l.split()[1] for l in lines if re.fullmatch(r"test \S+ \.\.\. FAILED", l))  # which of its tests
                failed.append(name)
                print(got.stdout)
            print(f"{'FAILED' if got.returncode else 'ok':6} {took:4.0f} s  {name}", flush=True)
            if got.returncode and os.environ.get("STOP_EARLY"):
                print(tell(name), flush=True)
                os._exit(1)  # without waiting for those that still run
    if not a.only and subprocess.run(["cargo", "test", "--workspace", "--doc", "--quiet"], cwd=ROOT).returncode:
        failed.append("examples in the documentation")
    print(f"{passed} tests passed in {len(todo)} programs")
    if failed:
        sys.exit(tell(", ".join(failed)))


if __name__ == "__main__":
    main()
