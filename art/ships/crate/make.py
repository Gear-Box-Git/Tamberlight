"""Writes client/assets/cargo/crate: two detail levels and crate.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from crate import ship                                  # noqa: E402
from shipkit.mesh import set_lod                        # noqa: E402

if __name__ == "__main__":
    out = os.path.join(HERE, "..", "..", "..", "client", "assets", "cargo", "crate")
    for lod in (0, 1):
        set_lod(lod)
        print(ship.build().export(out))
    with open(os.path.join(out, "crate.json"), "w") as f:
        json.dump(ship.record(), f, indent=1)
        f.write("\n")
