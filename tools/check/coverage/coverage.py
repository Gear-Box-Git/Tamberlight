#!/usr/bin/env python3
"""List every ship, job and usable model part that has no test (QAT-001)."""
import argparse, json, re, struct, sys
from collections import Counter
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PARTS = ("door", "seat", "ladder", "lift", "bay", "term")
KINDS = ("ship", "job", *PARTS)
NOT_THINGS = {"data/ships/drives", "data/jobs/clients.ron", "data/jobs/sites.ron", "data/jobs/spots.ron", "data/jobs/starts.ron"}  # facts about ships and jobs
RON_SKIP = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/|#!\[[^\]]*\]', re.S)


def glb_nodes(path):
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a .glb file (perhaps a Git LFS pointer)")
    version, total, size, kind = struct.unpack_from("<IIII", data, 4)
    if version != 2 or kind != 0x4E4F534A or total > len(data) or 20 + size > len(data):
        raise ValueError("damaged or unsupported .glb file")
    return [n.get("name", "") for n in json.loads(data[20:20 + size]).get("nodes", [])]


def map_keys(text):
    """The keys of a RON map such as { "tern": (...), "stray": (...) }."""
    keys, depth, last = [], 0, None
    for t in re.findall(r'"(?:\\.|[^"\\])*"|[^\s"]', text):
        if depth == 1 and t == ":" and last and last[0] == '"':
            keys.append(last[1:-1])
        depth += (t in "([{") - (t in ")]}")
        last = t
    return keys


def ron_items(path, name):
    """One file is one item, unless it is a map (each key is one) or a list (each `id: "..."` is one)."""
    text = RON_SKIP.sub(lambda m: m[1] or " ", path.read_text(encoding="utf-8")).strip()
    if not text:
        raise ValueError("empty file")
    ids = sorted(set(re.findall(r'\bid\s*:\s*"([^"]+)"', text)))
    if text[0] not in "[{":
        return [name], len(ids)
    if text[0] == "{" and (keys := map_keys(text)):
        return [f"{name}/{k}" for k in keys], 0
    if not ids:
        raise ValueError('a list with no id: "..." entries, so its contents cannot be counted')
    return [f"{name}/{i}" for i in ids], 0


def find_items(root):
    """Returns (item ids, problems, notes)."""
    items, problems, notes = [], [], []
    for kind, folder in (("ship", root / "data/ships"), ("job", root / "data/jobs")):
        for p in sorted(folder.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if not p.is_file() or p.name.startswith(".") or p.suffix == ".md" or any(
                    rel == n or rel.startswith(n + "/") for n in NOT_THINGS):
                continue
            if p.suffix != ".ron":
                notes.append(f"ignored, not .ron: {rel}")
                continue
            try:
                found, inside = ron_items(p, p.relative_to(folder).with_suffix("").as_posix())
            except ValueError as e:
                problems.append(f"{rel}: {e}")
                continue
            items += [f"{kind}:{f}" for f in found]
            if inside > 1:
                notes.append(f"counted as one {kind}, but has {inside} ids inside: {rel}")
    assets = root / "client" / "assets"
    for p in sorted(q for q in assets.rglob("*") if q.suffix.lower() == ".glb"):
        try:
            names = glb_nodes(p)
        except (ValueError, AttributeError, TypeError) as e:
            problems.append(f"{p.relative_to(root).as_posix()}: {e}")
            continue
        seen = Counter()
        for n in names:
            if (kind := n.lower().split("_")[0]) in PARTS and "_" in n:
                seen[n] += 1
                again = f"~{seen[n]}" if seen[n] > 1 else ""
                items.append(f"{kind}:{p.relative_to(assets).as_posix()}#{n}{again}")
    return items, problems, notes


def repo_file(root, path):
    """The file, or None if it is missing, a folder, or outside the repository."""
    p = (root / path).resolve()
    return p if p.is_file() and p.is_relative_to(root.resolve()) else None


def check_manifest(root, manifest):
    """Returns (usable patterns, problems). A test is "path" or "path::text that must be in it"."""
    good, problems = [], []
    for pattern, tests in manifest.items():
        bad = []
        if pattern.split(":")[0] not in KINDS or ":" not in pattern:
            bad.append("must start with one of " + ", ".join(k + ":" for k in KINDS))
        if not isinstance(tests, list) or not tests:
            bad.append("needs a list of at least one test path")
            tests = []
        for t in tests:
            path, _, name = t.partition("::")
            f = repo_file(root, path)
            if not f:
                bad.append(f"test does not exist: {path}")
            elif name and name not in f.read_text(encoding="utf-8", errors="replace"):
                bad.append(f"'{name}' is not in {path}")
        problems += [f"covered.json, {pattern}: {b}" for b in bad]
        if not bad:
            good.append(pattern)
    return good, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=REPO)
    ap.add_argument("--manifest", type=Path, default=HERE / "covered.json")
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        ap.error(f"no such folder: {args.root}")
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        assert isinstance(manifest, dict), "must be an object of pattern: [tests]"
    except (OSError, ValueError, AssertionError) as e:
        ap.error(f"cannot use {args.manifest}: {e}")
    items, problems, notes = find_items(args.root)
    patterns, more = check_manifest(args.root, manifest)
    problems += more
    untested = [i for i in items if not any(fnmatchcase(i, p) for p in patterns)]
    wide = [i for i in items if i not in untested and i not in patterns]
    notes += [f"covered.json, {p}: fits nothing in the repository" for p in patterns
              if not any(fnmatchcase(i, p) for i in items)]
    for label, lines in (("UNTESTED", untested), ("PROBLEM", problems), ("note", notes)):
        for line in lines:
            print(f"{label} {line}")
    if not items and not problems:
        print("nothing to cover yet")
        return 0
    counts = Counter(i.split(":")[0] for i in items)
    print("found: " + ", ".join(f"{k} {counts[k]}" for k in KINDS))
    print(f"{len(items) - len(untested)} of {len(items)} listed as tested ({len(wide)} only through a wildcard), "
          f"{len(problems)} problems")
    return int(bool(untested or problems))


if __name__ == "__main__":
    sys.exit(main())
