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
        if not any(r is None for _, r in reasons):
            name = re.search(r"\b[A-Z]{3}-\d{3}\b", line)
            detail = "; ".join(f"{k} {r}" for k, r in reasons) or "no link beside it"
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
