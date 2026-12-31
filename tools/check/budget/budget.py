"""Fails if a model is heavier than docs/PERFORMANCE.md allows. Needs only Python.

    python tools/check/budget/budget.py          only what is over
    python tools/check/budget/budget.py --all    every model, heaviest first

Triangles and surfaces are counted in the file as stored. Surfaces matter as much: each is at least one draw,
and one more for every shadow it falls into.
"""
import fnmatch
import json
import struct
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[3] / "client/assets"

# File name pattern, then the most triangles and surfaces. The first that fits counts. * also crosses folders.
BUDGET = [
    ("ships/*/*_out_lod0.glb", 260_000, 220),
    ("ships/*/*_out_lod1.glb", 60_000, 110),
    ("ships/*/*_out_lod2.glb", 12_000, 60),
    ("ships/*/*_in.glb", 550_000, 350),  # all rooms; at most 320,000 and 200 in sight at once
    ("ships/*.glb", 60_000, 60),
    ("character/*_lod1.glb", 17_000, 21),
    ("character/*_lod2.glb", 4_500, 21),
    ("character/*.glb", 65_000, 21),
    ("places/*.glb", 900_000, 350),
    ("animals/*_lod1.glb", 12_000, 12),
    ("animals/*_lod2.glb", 4_000, 12),
    ("animals/*.glb", 60_000, 21),
    ("gear/*.glb", 40_000, 50),  # with their simpler versions in the same file
    ("bases/*.glb", 900_000, 400),  # a kit, of which a base uses some
    ("*.glb", 40_000, 40),
]

# Models that were over when the check was made, with what they may weigh until someone gets to them.
# Lower or remove these. Never raise one: that is what the check is for.
FOR_NOW = {
    "places/vantry.glb": (1_061_000, 495),  # real goods, clinic, pads and towers; repeated goods belong in a kit
    "places/harrow.glb": (900_000, 380),  # written job boards
    "animals/sill_giant.glb": (91_300, 21),  # these five grew fur, hides and mouths before the check was here
    "animals/gas_drifter.glb": (75_400, 21),
    "animals/pack_hunter.glb": (64_400, 21),
    "animals/ice_eel.glb": (63_000, 21),
    "animals/dune_grazer.glb": (60_500, 21),
}


def weigh(path):
    data = path.read_bytes()
    g = json.loads(data[20 : 20 + struct.unpack("<I", data[12:16])[0]])
    count = g.get("accessors", [])
    parts = [p for m in g.get("meshes", []) for p in m["primitives"]]
    corners = [count[p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"] for p in parts]
    return sum(corners) // 3, len(parts)


def limits(path):
    return next((t, s) for pattern, t, s in BUDGET if fnmatch.fnmatch(path.as_posix(), pattern))


def main():
    rows = []
    over = 0
    for path in ASSETS.rglob("*.glb"):
        name = path.relative_to(ASSETS)
        t, s = weigh(path)
        most_t, most_s = FOR_NOW.get(name.as_posix(), limits(name))
        bad = t > most_t or s > most_s
        over += bad
        rows.append((t, s, name.as_posix(), most_t, most_s, bad))
    for t, s, name, most_t, most_s, bad in sorted(rows, reverse=True):
        if bad or "--all" in sys.argv:
            print(f"{'OVER ' if bad else '     '}{t:>9,} of {most_t:>9,} triangles {s:>4} of {most_s:>4} surfaces  {name}")
    unknown = [n for n in FOR_NOW if not (ASSETS / n).exists()]
    if unknown:
        print("no longer there, so take them out of FOR_NOW:", ", ".join(unknown))
    print(f"{len(rows)} models, {over} over budget")
    return 1 if over or unknown else 0


if __name__ == "__main__":
    sys.exit(main())
