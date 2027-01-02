#!/usr/bin/env python3
"""Runs the workspace's Rust tests like `cargo test --workspace`, but several test programs at a time.

  rust_tests.py                         everything
  rust_tests.py --only tl-bots          these packages' tests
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
    got = subprocess.run([program], cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    return f"{package} {name}", got, time.monotonic() - start


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="+")
    p.add_argument("--except", nargs="+", dest="without", default=[])
    p.add_argument("--at-once", type=int, default=3)
    a = p.parse_args()
    todo = list(programs([f"--package={o}" for o in a.only] if a.only else ["--workspace", *(f"--exclude={w}" for w in a.without)]))
    # Those in /tests belong to tl-bots, and run only if its Cargo.toml names them, which a merge can lose.
    if "tl-bots" in (a.only or ["tl-bots"]) and "tl-bots" not in a.without:
        lost = {f.stem for f in ROOT.glob("tests/*.rs")} - {t[1] for t in todo}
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
