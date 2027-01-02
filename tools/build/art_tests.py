#!/usr/bin/env python3
"""Runs the tests of the art scripts, several at a time. Like `python -m unittest discover` in each folder, and no less.

  art_tests.py                      all of them, and the searches for stand-in print and for surfaces that flicker
  art_tests.py --at-once 2          with less memory
  art_tests.py --part 1/2           every second share of them, for one of two machines

With STOP_EARLY set, as in the merge train, it ends at the first failure.
"""
import argparse, io, multiprocessing, os, subprocess, sys, time, unittest, warnings
from pathlib import Path

from touches import tell

ROOT = Path(__file__).resolve().parents[2]
# Where they are, and the folder that their imports start from.
FOLDERS = (("art/ships/tests", "art/ships/tests"), ("art/places", "."), ("art/print", "."), ("art/vehicles", "art/vehicles"), ("art/gear", "art/gear"))  # the longest first


# Files of which every test goes to a process of its own, because each takes long. The tests of any other file in
# art/places stay together: reading the building kits takes up to a minute, and the tests themselves seconds.
APART = {"test_places"}


# Searches through every finished model: stand-in print, and two colours in one plane, which flicker.
SEARCHES = {"bars": ["tools/check/print/bars.py"], "level": ["-W", "ignore", "tools/inspect/level.py"]}


def tests(suite):
    for t in suite:
        yield from tests(t) if isinstance(t, unittest.TestSuite) else (t,)


def shares():
    """What goes to one process: one test, a whole class if it prepares something for all its tests, or a whole file."""
    out = {}
    for folder, top in FOLDERS:
        sys.path.insert(0, str(ROOT / top))
        for t in tests(unittest.TestLoader().discover(str(ROOT / folder), "test_*.py", str(ROOT / top))):
            whole = "setUpClass" in vars(type(t)) or isinstance(t, unittest.loader._FailedTest)
            name = t.id().rpartition(".")[0] if whole else t.id()
            if folder == "art/places" and not isinstance(t, unittest.loader._FailedTest) and type(t).__module__.rpartition(".")[2] not in APART:
                name = type(t).__module__
            out.setdefault((folder, top, name), []).append(t.id())
    return out


def part_of(found, part):
    """Every n-th share, from the k-th. Whole files come first, because they take longest."""
    k, n = map(int, part.split("/"))
    assert 1 <= k <= n, part
    names = sorted(found, key=lambda s: -len(found[s]))
    return {s: found[s] for s in names[k - 1 :: n]}


def run(share):
    folder, top, name = share
    start = time.monotonic()
    if name in SEARCHES:
        got = subprocess.run([sys.executable, *SEARCHES[name]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        return name, 1, got.returncode == 0, got.stdout, time.monotonic() - start
    warnings.simplefilter("ignore", ResourceWarning)
    sys.path.insert(0, str(ROOT / top))
    said = io.StringIO()
    got = unittest.TextTestRunner(said, buffer=True, warnings="ignore").run(unittest.defaultTestLoader.loadTestsFromName(name))
    return name, got.testsRun, got.wasSuccessful(), said.getvalue(), time.monotonic() - start


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--at-once", type=int, default=os.cpu_count() or 1)
    p.add_argument("--part", default="1/1")
    a = p.parse_args()
    os.chdir(ROOT)
    path = list(sys.path)
    found = part_of(shares(), a.part)
    sys.path[:] = path  # bpy adds folders in which the processes below would find another, broken bpy
    searches = list(SEARCHES) if a.part.startswith("1/") else []
    todo = [("", ".", s) for s in searches] + list(found)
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
    wanted = len(searches) + sum(map(len, found.values()))
    print(f"{ran} of {wanted} tests ran")
    if failed or ran != wanted:
        sys.exit(tell(", ".join(failed)))


if __name__ == "__main__":
    main()
