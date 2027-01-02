#!/usr/bin/env python3
"""Lists where people, desks, pads and rooms are at every outpost and port, for writing jobs.

    python3 tools/check/jobs/places.py [words of a name or scene ...]

Positions are metres in the place's own axes, as `near: At("scene")` in data/jobs wants them."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
MOON = {"1": "Ondra", "2": "Oru", "3": "Sill", "4": "Hale"}
KEPT = re.compile(r"npc|term|seat|bed|pad|drop|stall|desk|interior|hall|dock|spawn|door|way")


def points(scene):
    text = (ROOT / f"client/assets/places/{scene}.ron").read_text()
    found = re.findall(r'name: "([^"]+)"[^\n]*?\bat: \(([-\d., e]+)\)|name: "([^"]+)"[^\n]*?\(([-\d.]+, [-\d.]+, [-\d.]+)\)', text)
    return [(a or c, b or d) for a, b, c, d in found if KEPT.match(a or c)]


def main():
    words = [w.lower() for w in sys.argv[1:]]
    sites = (ROOT / "data/world/sites.ron").read_text()
    row = r'\(id: (\d+), name: "([^"]+)", scene: "([^"]+)", kind: \w+, radius: ([\d.]+),\s*place: ([^\n]+)'
    places = [(f'At("{scene}")', name, scene, radius, where) for _, name, scene, radius, where in re.findall(row, sites)]
    places += [("Vantry", "Vantry", "vantry", "", "on Oru"), ("Corrin", "Corrin hangar 1, in its own axes", "corrin_hangar", "", "")]
    for near, name, scene, radius, where in places:
        if words and not any(w in f"{name} {scene}".lower() for w in words):
            continue
        where = re.sub(r"body: (\d)", lambda m: f"on {MOON.get(m[1], m[1])}", where)
        print(f"\n## {name}, near: {near}, reaches {radius} m, {where}")
        print("; ".join(f"{n} ({at})" for n, at in points(scene)))


if __name__ == "__main__":
    main()
