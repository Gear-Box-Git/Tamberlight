#!/usr/bin/env python3
"""The one list of every asset: what was checked, what failed, what was fixed. One small file per ship, place or group, in assets/.

    python3 tools/inspect/assets.py update                      find every asset, refresh the machine's counts, keep what people wrote
    python3 tools/inspect/assets.py look ship_tern galley --picture /mnt/project-files/checks/tern-inside/galley.jpg \\
            --open "cushions are plain blocks" --fixed "extinguisher rebuilt" --states "lamps on, power off"
    python3 tools/inspect/assets.py status [--open]             how much is done, and what is still wrong
    python3 tools/inspect/assets.py check                       exit 1 if a row says it was looked at and has no picture

Two people only clash if they edit the same ship or place. An asset counts as looked at only when a picture is named.
"""
import argparse
import csv
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT / "client/assets"
LIST, FOUND = HERE / "assets", HERE / "found"
CHECKS = ("loose", "ends", "signs", "room")
MACHINE = ["asset", "file", "tris", *CHECKS]
PEOPLE = ["by_eye", "picture", "states", "open", "fixed"]
SEP = " | "


def glb(path):
    """Triangles of each named part."""
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    d = json.loads(b[20:20 + n])
    out = Counter()
    for i, node in enumerate(d.get("nodes", [])):
        if "mesh" in node:
            for q in d["meshes"][node["mesh"]]["primitives"]:
                a = d["accessors"][q["indices"] if "indices" in q else q["attributes"]["POSITION"]]
                out[node.get("name", str(i))] += a["count"] // 3
    return out


def found(kind, name):
    f = FOUND / f"{kind}_{name}.json"
    return json.loads(f.read_text()) if f.exists() else None


def tally(rows):
    c = Counter(x["check"] for x in rows)
    return {k: c[k] for k in CHECKS}


def everything():
    """{group: [row]} for all assets the game ships with."""
    out = defaultdict(list)
    seen = set()

    def add(group, asset, path, tris="", counts=None):
        out[group].append(dict(asset=asset, file=os.path.relpath(path, ASSETS), tris=tris, **(counts or dict.fromkeys(CHECKS, ""))))
        seen.add(path)

    for folder in sorted((ASSETS / "ships").iterdir()):
        info = folder / f"{folder.name}.json"
        if not info.exists():
            continue
        name, group = folder.name, f"ship_{folder.name}"
        faults = found("ship", name)
        rooms = json.loads(info.read_text()).get("rooms", [])
        by = defaultdict(list)
        for x in faults or []:
            at = x["at"]
            room = next((r["name"] for r in rooms if not x["part"].startswith("out:") and all(r["min"][k] - .15 <= at[k] <= r["max"][k] + .3 for k in range(3))), None)
            by[room or ("outside" if x["part"].startswith("out:") else "inside, other")].append(x)
        for p in sorted(folder.glob("*_out_lod*.glb")):
            near = p.stem.endswith("lod0")
            add(group, "outside" if near else f"outside from afar {p.stem[-1]}", p, sum(glb(p).values()), tally(by["outside"]) if near and faults is not None else None)
        inside = folder / f"{name}_in.glb"
        if inside.exists():
            add(group, "inside, whole", inside, sum(glb(inside).values()), tally(by["inside, other"]) if faults is not None else None)
            for r in rooms:
                add(group, r["name"], inside, "", tally(by[r["name"]]) if faults is not None else None)
        for m in sorted({x["group"] for x in json.loads(info.read_text()).get("motions", [])}):
            add(group, f"moves: {m}", info)

    pieces = defaultdict(dict)
    for info in sorted((ASSETS / "places").glob("*.json")):
        d = json.loads(info.read_text())
        if "instances" not in d:
            continue
        name, faults = info.stem, found("place", info.stem)
        own = [x for x in faults or [] if x["part"].startswith("own:") or not x["part"]]
        for x in faults or []:
            if x not in own:
                pieces[re.split(r"[#/@]", x["part"])[0]].setdefault((x["check"], x["what"], str(x.get("size", x.get("thick")))), x)
        model = info.with_suffix(".glb")
        whole = model if model.exists() else info
        add(f"place_{name}", "whole place", whole, sum(glb(model).values()) if model.exists() else "", tally(own) if faults is not None else None)
        seen.add(info)
        if model.exists():
            for part, n in sorted(glb(model).items()):
                if not part.startswith("standin"):
                    add(f"place_{name}", part, model, n, tally([x for x in own if re.match(rf"own:{re.escape(part)}[@/]", x["part"])]) if faults is not None else None)
    for p in sorted((ASSETS / "places").glob("*.glb")):
        if p not in seen:
            for part, n in sorted(glb(p).items()):
                add(f"kit_{p.stem}", part, p, n, tally(pieces[part].values()) if FOUND.exists() else None)

    group = lambda p: {"gear": "gear_" + p.parts[1], "character": "people"}.get(p.parts[0], p.parts[0])
    for p in sorted(ASSETS.rglob("*.glb")):
        if p in seen or "stand_in" in p.name:
            continue
        r = p.relative_to(ASSETS)
        if r.parts[0] == "bases":
            for part, n in sorted(glb(p).items()):
                add("bases", part, p, n)
        elif not re.search(r"_lod[1-9]$", p.stem):
            add(group(r), p.stem, p, sum(glb(p).values()))
        else:
            add(group(r), p.stem, p, sum(glb(p).values()))
    for p in sorted((ASSETS / "print").glob("*.png")):
        add("print", p.stem, p)
    spots = ROOT / "data/world/places.json"
    for p in json.loads(spots.read_text()):
        if p["body"] > 0:
            add("moons", p["id"], spots)
    return out


def read(group):
    f = LIST / f"{group}.csv"
    return {r["asset"]: r for r in csv.DictReader(f.open(newline=""))} if f.exists() else {}


def write(group, rows):
    LIST.mkdir(exist_ok=True)
    with (LIST / f"{group}.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, MACHINE + PEOPLE, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def update():
    now = everything()
    for group, rows in now.items():
        old = read(group)
        for r in rows:
            was = old.pop(r["asset"], {})
            r.update({k: was.get(k) or ("no" if k == "by_eye" else "") for k in PEOPLE})
        for r in old.values():                                            # gone from the game, but somebody wrote about it
            if r["picture"] or r["open"] or r["fixed"]:
                r["file"] = "gone"
                rows.append(r)
        write(group, rows)
    for f in LIST.glob("*.csv"):
        if f.stem not in now and not any(r["picture"] or r["open"] or r["fixed"] for r in read(f.stem).values()):
            f.unlink()
    return sum(map(len, now.values())), len(now)


def look(group, asset, picture=None, open_=(), fixed=(), states=None):
    rows = read(group)
    if asset not in rows:
        sys.exit(f"no {asset!r} in {group}: " + ", ".join(rows) if rows else f"no list called {group}")
    r = rows[asset]
    add = lambda old, new: SEP.join([*filter(None, old.split(SEP)), *[x for x in new if x not in old.split(SEP)]])
    if picture:
        if picture.startswith("/") and not Path(picture).exists() or picture.startswith("tools/") and not (ROOT / picture).exists():
            sys.exit(f"no picture at {picture}")
        r["picture"], r["by_eye"] = add(r["picture"], [picture]), "yes"
    r["open"] = SEP.join(x for x in add(r["open"], open_).split(SEP) if x and x not in fixed)
    r["fixed"] = add(r["fixed"], fixed)
    r["states"] = add(r["states"], states or [])
    write(group, rows.values())


def bad():
    return [f"{f.stem}: {r['asset']}" for f in sorted(LIST.glob("*.csv")) for r in read(f.stem).values() if r["by_eye"] not in ("yes", "no") or r["by_eye"] == "yes" and not r["picture"].strip()]


def status(show):
    total = Counter()
    for f in sorted(LIST.glob("*.csv")):
        rows = read(f.stem).values()
        c = Counter(yes=sum(r["by_eye"] == "yes" for r in rows), all=len(rows), open=sum(len([x for x in r["open"].split(SEP) if x]) for r in rows), fixed=sum(len([x for x in r["fixed"].split(SEP) if x]) for r in rows), machine=sum(int(r[k] or 0) for r in rows for k in CHECKS))
        total += c
        print(f"{f.stem:28} looked at {c['yes']:4} of {c['all']:4}   open {c['open']:3}   fixed {c['fixed']:3}   machine finds {c['machine']}")
        for r in rows if show else ():
            if r["open"]:
                print(f"    {r['asset']}: {r['open']}   {r['picture']}")
    print(f"{'all':28} looked at {total['yes']:4} of {total['all']:4}   open {total['open']:3}   fixed {total['fixed']:3}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="do", required=True)
    s.add_parser("update"); s.add_parser("check")
    s.add_parser("status").add_argument("--open", action="store_true")
    q = s.add_parser("look")
    q.add_argument("group"); q.add_argument("asset"); q.add_argument("--picture")
    for k in ("open", "fixed", "states"):
        q.add_argument("--" + k, action="append", default=[])
    a = p.parse_args()
    if a.do == "update":
        print("%d assets in %d lists" % update())
    elif a.do == "status":
        status(a.open)
    elif a.do == "look":
        look(a.group, a.asset, a.picture, a.open, a.fixed, a.states)
    rows = bad()
    if rows:
        sys.exit("looked at, but no picture:\n  " + "\n  ".join(rows))


if __name__ == "__main__":
    main()
