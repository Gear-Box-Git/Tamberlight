#!/usr/bin/env python3
"""Runs the tests of the art scripts, several at a time. Like `python -m unittest discover` in each folder, and no less.

  art_tests.py                      all of them, and the search for stand-in print
  art_tests.py --at-once 2          with less memory

With STOP_EARLY set, as in the merge train, it ends at the first failure.
"""
import argparse, io, multiprocessing, os, subprocess, sys, time, unittest, warnings
from pathlib import Path

from touches import tell

ROOT = Path(__file__).resolve().parents[2]
# Where they are, and the folder that their imports start from.
FOLDERS = (("art/ships/tests", "art/ships/tests"), ("art/places", "."), ("art/print", "."), ("art/gear", "art/gear"))  # the longest first


def tests(suite):
    for t in suite:
        yield from tests(t) if isinstance(t, unittest.TestSuite) else (t,)


def shares():
    """What goes to one process: one test, or a whole class if it prepares something for all its tests."""
    out = {}
    for folder, top in FOLDERS:
        sys.path.insert(0, str(ROOT / top))
        for t in tests(unittest.TestLoader().discover(str(ROOT / folder), "test_*.py", str(ROOT / top))):
            whole = "setUpClass" in vars(type(t)) or isinstance(t, unittest.loader._FailedTest)
            out.setdefault((folder, top, t.id().rpartition(".")[0] if whole else t.id()), []).append(t.id())
    return out


def run(share):
    folder, top, name = share
    start = time.monotonic()
    if name == "bars":
        got = subprocess.run([sys.executable, "tools/check/print/bars.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        return name, 1, got.returncode == 0, got.stdout, time.monotonic() - start
    warnings.simplefilter("ignore", ResourceWarning)
    sys.path.insert(0, str(ROOT / top))
    said = io.StringIO()
    got = unittest.TextTestRunner(said, buffer=True, warnings="ignore").run(unittest.defaultTestLoader.loadTestsFromName(name))
    return name, got.testsRun, got.wasSuccessful(), said.getvalue(), time.monotonic() - start


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--at-once", type=int, default=os.cpu_count() or 1)
    a = p.parse_args()
    os.chdir(ROOT)
    path = list(sys.path)
    found = shares()
    sys.path[:] = path  # bpy adds folders in which the processes below would find another, broken bpy
    todo = [("", ".", "bars"), *found]
    ran, failed = 0, []
    # A process of its own for each, because some tests leave settings or much memory behind.
    with multiprocessing.get_context("spawn").Pool(a.at_once, maxtasksperchild=1) as pool:
        for name, count, good, said, took in pool.imap_unordered(run, todo):
            ran += count
            if not good:
                failed.append(name)
                print(said)
            print(f"{'ok' if good else 'FAILED':6} {took:4.0f} s  {name}", flush=True)
            if failed and os.environ.get("STOP_EARLY"):
                break
    wanted = 1 + sum(map(len, found.values()))
    print(f"{ran} of {wanted} tests ran")
    if failed or ran != wanted:
        sys.exit(tell(", ".join(failed)))


if __name__ == "__main__":
    main()
