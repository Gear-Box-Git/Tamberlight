#!/usr/bin/env python3
"""Build a ship: python art/ships/build.py tern [--quick] [--lods 0]

Runs art/ships/<name>/ship.py build() once per detail level, writes client/assets/ships/<name>/,
then checks the result. --quick paints at a quarter size, for looking at shapes.
"""
import argparse
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "..", "client", "assets", "ships")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("ship")
    a.add_argument("--quick", action="store_true")
    a.add_argument("--lods", default="0,1,2")
    a.add_argument("--out", default=None)
    a.add_argument("--no-check", action="store_true")
    a.add_argument("--no-solids", action="store_true", help="leave out the shapes made from the model, which take minutes on a big ship")
    o = a.parse_args()
    if o.quick:
        os.environ["SHIPKIT_QUICK"] = "1"
    from shipkit.mesh import set_lod
    mod = importlib.import_module(f"{o.ship}.ship")
    out = os.path.abspath(o.out or os.path.join(OUT, o.ship))
    for lod in map(int, o.lods.split(",")):
        t = time.time()
        set_lod(lod)
        print(f"lod {lod}:", mod.build().export(out), f"{time.time()-t:.0f}s", flush=True)
    if o.lods == "0,1,2" and not o.no_solids:
        import solids
        print("solids:", solids.fill(out), flush=True)
    if not o.no_check:
        import check
        sys.exit(check.main([out]))


if __name__ == "__main__":
    main()
