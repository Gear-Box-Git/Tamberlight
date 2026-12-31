#!/usr/bin/env python3
"""Check that every ticked requirement links to a test or capture that exists (WORKSTREAMS rule 5)."""
import argparse, re, sys
from pathlib import Path
from urllib.parse import unquote
from coverage import REPO, repo_file

TICKED = re.compile(r"\[[xX]\](?!\()")
BOX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[[ xX]\]")
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)")
TEST = re.compile(r"#\[(?:\w+::)*test\b|proptest!|\bdef test_|\bfunc test_")
IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def why_not(root, base, link):
    """None if the link is good evidence, else the reason it is not."""
    if re.match(r"\w+:", link):
        return "is a web address, which cannot be checked here"
    path = unquote(link.split("#")[0])
    f = repo_file(root, root / path.lstrip("/") if path.startswith("/") else base / path)
    if not f:
        return "does not exist in the repository"
    if f.suffix.lower() in IMAGES or "tests" in f.relative_to(root.resolve()).parts[:-1]:
        return None
    return None if TEST.search(f.read_text(encoding="utf-8", errors="replace")) else "is neither a test nor a capture"


def named_evidence(root, text):
    """Reasons against evidence written as _Test:_ `name` in `path` or _Evidence:_ `path`: `name`.

    None if there is none written that way. An empty list means it holds."""
    m = re.search(r"\b_?(?:Test|Evidence):_?\s(.*)", text)
    if not m:
        return None
    code = re.findall(r"`([^`]+)`", m[1])
    paths = [w for c in code for w in c.split() if "/" in w and re.search(r"\.\w+$", w)]
    names = [c for c in code if re.fullmatch(r"[a-z]\w*_\w+", c)]
    if not paths:
        return ["names no file"]
    reasons, texts, last, proof = [], [], None, False
    for p in paths:
        # `tests/b.rs` after `crates/x/tests/a.rs` is short for a file of the same crate.
        f = repo_file(root, p) or next(
            (f for d in (last.parents if last else ()) if d.is_relative_to(root.resolve()) and (f := repo_file(root, d / p))), None)
        if not f:
            reasons.append(f"{p} does not exist in the repository")
            continue
        last = f
        texts.append(f.read_text(encoding="utf-8", errors="replace"))
        proof |= bool(f.name.startswith("check") or "tests" in f.relative_to(root.resolve()).parts[:-1] or TEST.search(texts[-1]))
    if not proof and not reasons:
        reasons.append(" ".join(paths) + " is neither a test nor a check")
    return reasons + [f"{n} is not in the named files" for n in names
                      if not any(re.search(rf"\b{n}\b", t) for t in texts)]


def check(root, doc):
    """Returns (boxes, ticked, problems)."""
    lines, boxes, ticked, problems = doc.read_text(encoding="utf-8").splitlines(), 0, 0, []
    for i, line in enumerate(lines):
        boxes += bool(BOX.match(line))
        if not TICKED.search(re.sub(r"`[^`]*`", "", line)):
            continue
        ticked += 1
        text = line
        for more in lines[i + 1:]:          # indented lines below belong to the same item
            if not re.match(r"\s+\S", more) or BOX.match(more):
                break
            text += " " + more
        reasons = [(k, why_not(root, doc.parent, k)) for k in LINK.findall(text)]
        named = named_evidence(root, text)
        if named or (named is None and not any(r is None for _, r in reasons)):
            name = re.search(r"\b[A-Z]{3}-\d{3}\b", line)
            detail = "; ".join(named or [f"{k} {r}" for k, r in reasons]) or "no link beside it"
            problems.append(f"line {i + 1}, {name[0] if name else line.strip()[:60]}: {detail}")
    return boxes, ticked, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=REPO)
    args = ap.parse_args(argv)
    doc = args.root / "docs/REQUIREMENTS.md"
    if not doc.is_file():
        ap.error(f"no such file: {doc}")
    boxes, ticked, problems = check(args.root, doc)
    for p in problems:
        print("NO EVIDENCE " + p)
    if not boxes:
        print("PROBLEM no tick boxes found; has the file's format changed?")
    print(f"{ticked} of {boxes} boxes ticked, {len(problems)} without evidence")
    return int(bool(problems or not boxes))


if __name__ == "__main__":
    sys.exit(main())
