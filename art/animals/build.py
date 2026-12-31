"""Build animals: python build.py [names...] [--fast]. Run several at once for speed."""
import importlib, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "../../client/assets/animals")
ALL = dict(dune_grazer="grazer", pack_hunter="hunter", cave_crab="crab", ice_eel="eel", gas_drifter="drifter", sill_giant="giant")


def main():
    from kit import finish
    args = [a for a in sys.argv[1:] if not a.startswith("--")] or list(ALL)
    fast = "--fast" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    for name in args:
        t = time.time()
        m = importlib.import_module(ALL[name])
        c = m.build()
        c.meta.update(name=name, forward="-Z", up="+Y")
        finish(c, m.paint, m.DETAIL, f"{OUT}/{name}.glb", 512 if fast else 2048)
        with open(f"{OUT}/{name}.json", "w") as f:
            json.dump(c.meta, f, indent=1)
        print(f"  {time.time() - t:.0f} s")


main()
