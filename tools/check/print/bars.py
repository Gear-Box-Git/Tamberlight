#!/usr/bin/env python3
"""Finds stand-in print in finished models: rows of plain bars where writing should be, and blank paper.

    python3 tools/check/print/bars.py                     every ship inside, ship outside, prop and place
    python3 tools/check/print/bars.py path/to/model.glb   only these
    python3 tools/check/print/bars.py --since origin/main only those that differ from that version

Prints each find and exits with 1 if there are any over the number `known.json` allows that model:
some are real slats and ribs, some are still to be replaced. Lower the number when you replace them, never raise it for new print.
It looks at shapes, not names, so it also catches stand-ins that somebody draws in a new way:

  bars   two or more thin flat strips, level with each other, lined up at one end or centred
  blank  four or more thin plain sheets of paper size on one flat board

Real writing is raised letters, or a printed sheet from art/print (material "print_...").
"""
import io
import json
import struct
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "client/assets"
KNOWN = Path(__file__).with_name("known.json")
THIN = 0.0062        # metres: paper on a board is thinner than this
INK = 0.0045         # and printing is thinner than this. Vent slats and armour ribs are thicker
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read(path):
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[12:16])[0]
    return json.loads(raw[20:20 + n]), raw[28 + n:]


def array(doc, blob, i):
    a = doc["accessors"][i]
    v = doc["bufferViews"][a["bufferView"]]
    kind, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
    at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    step = v.get("byteStride", 0) or kind.itemsize * w
    if step == kind.itemsize * w:
        return np.frombuffer(blob, kind, a["count"] * w, at).reshape(-1, w)
    rows = np.frombuffer(blob, "u1", step * (a["count"] - 1) + kind.itemsize * w, at)
    ids = np.arange(a["count"])[:, None] * step + np.arange(kind.itemsize * w)
    return rows[ids].copy().view(kind).reshape(-1, w)


def picture(doc, blob, m):
    t = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if t is None or m.get("name") != "palette":
        return None
    from PIL import Image
    v = doc["bufferViews"][doc["images"][doc["textures"][t["index"]]["source"]]["bufferView"]]
    at = v.get("byteOffset", 0)
    return np.asarray(Image.open(io.BytesIO(blob[at:at + v["byteLength"]])).convert("RGB")) / 255.0


def loose(points, tris):
    """Which loose piece each triangle belongs to. Corners in the same place join."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, at = np.unique(np.round(points, 4), axis=0, return_inverse=True)
    t = at.ravel()[tris]
    n = int(at.max()) + 1
    a, b = np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]]
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)
    return lab[t[:, 0]]


def plates(path):
    """Every loose thin flat rectangle: node, material, light 0 to 1, centre, its axes and its size, longest first."""
    doc, blob = read(path)
    mats = doc.get("materials", [])
    pics = [picture(doc, blob, m) for m in mats]
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        for pr in doc["meshes"][node["mesh"]]["primitives"]:
            m = mats[pr["material"]] if "material" in pr else {}
            name = m.get("name", "")
            if name.startswith("print"):
                continue
            p = array(doc, blob, pr["attributes"]["POSITION"]).astype(float)
            tris = array(doc, blob, pr["indices"]).reshape(-1, 3).astype(int)
            if not len(tris):
                continue
            lab = loose(p, tris)
            order = np.argsort(lab, kind="stable")
            for run in np.split(order, np.flatnonzero(np.diff(lab[order])) + 1):
                if len(run) < 2:
                    continue
                ids = np.unique(tris[run])
                if len(run) > 60:
                    size = np.ptp(p[ids], axis=0)
                    if size.max() < 0.08 and size.min() < THIN:      # a letter with many corners, such as an S
                        yield dict(node=node["name"], letter=(p[ids].min(0) + p[ids].max(0)) / 2)
                    continue
                q = p[ids]
                lo, hi = q.min(0), q.max(0)
                if (hi - lo).max() > 1.6 or (hi - lo).max() < 0.008:
                    continue
                # its axes: the normal of its biggest face, then the longest edge in that face
                a, b, c = (p[tris[run][:, k]] for k in range(3))
                cr = np.cross(b - a, c - a)
                area = np.linalg.norm(cr, axis=1)
                if area.max() <= 0:
                    continue
                n = cr[area.argmax()] / area.max()
                k = area.argmax()
                e = np.array([b[k] - a[k], c[k] - b[k], a[k] - c[k]])
                e = e[np.argsort(-np.linalg.norm(e, axis=1))[1]]      # the longest is the diagonal
                u = e / (np.linalg.norm(e) or 1)
                w = np.cross(n, u)
                s = [np.ptp(q @ d) for d in (u, w, n)]
                if s[2] > THIN or s[0] * s[1] <= 0:
                    continue
                if area.sum() < 1.7 * s[0] * s[1] * (1 if s[2] < 1e-5 else 2) * 0.55:   # a letter or a ring, not a plate
                    if max(s[:2]) < 0.08:
                        yield dict(node=node["name"], letter=(lo + hi) / 2)
                    continue
                if s[1] > s[0]:
                    u, w, s = w, u, [s[1], s[0], s[2]]
                mid = u * (q @ u).min() + u * s[0] / 2 + w * (q @ w).min() + w * s[1] / 2 + n * (q @ n).mean()
                col = np.array(m.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])[:3]) ** (1 / 2.2)
                pic = pics[pr["material"]] if "material" in pr else None
                if pic is not None:
                    uv = array(doc, blob, pr["attributes"]["TEXCOORD_0"])[ids[0]]
                    col = pic[int(uv[1] % 1 * len(pic)) % len(pic), int(uv[0] % 1 * len(pic)) % len(pic)]
                elif "COLOR_0" in pr["attributes"]:
                    c0 = array(doc, blob, pr["attributes"]["COLOR_0"])
                    col = col * (c0[ids[0]][:3] / (255.0 if c0.dtype == np.uint8 else 65535.0 if c0.dtype == np.uint16 else 1.0)) ** (1 / 2.2)
                yield dict(node=node["name"], mat=name, light=float(col.mean()), mid=mid, u=u, w=w, n=n, s=s)


def close(a, b, k=0.995):
    return abs(float(a @ b)) > k


def groups(items, joins):
    left, out = list(items), []
    while left:
        g, todo = [], [left.pop()]
        while todo:
            x = todo.pop()
            g.append(x)
            near = [y for y in left if joins(x, y)]
            left = [y for y in left if not any(y is z for z in near)]
            todo += near
        out.append(g)
    return out


def finds(path):
    cells = defaultdict(list)
    bars, sheets = [], []
    letters = defaultdict(list)
    found = []
    for q in plates(path):
        if "letter" in q:
            letters[q["node"]].append(q["letter"])
        else:
            found.append(q)
    for q in found:
        if q["node"] in letters:                    # a card with raised letters on it is written, not blank
            d = np.array(letters[q["node"]]) - q["mid"]
            on = (np.abs(d @ q["u"]) < q["s"][0] / 2) & (np.abs(d @ q["w"]) < q["s"][1] / 2) & (np.abs(d @ q["n"]) < 0.004)
            if on.any():
                continue
        if q["mat"].startswith(("light", "lamp", "glass", "screen")):
            continue
        long, short, _ = q["s"]
        if 0.02 <= long <= 1.0 and 0.0015 <= short <= 0.09 and long / short >= 2.4 and q["s"][2] <= INK:
            bars.append(q)
        elif abs(q["n"][1]) > 0.99 and abs(q["mid"][1]) < 0.012:    # stripes painted on a floor, not paper
            continue
        elif 0.09 <= long <= 0.42 and long / short <= 2.2 and q["light"] > 0.42:
            sheets.append(q)

    def same_text(a, b):
        d = b["mid"] - a["mid"]
        h = max(a["s"][1], b["s"][1])
        if abs(a["s"][1] - b["s"][1]) > 0.15 * h or a["mat"] != b["mat"] or abs(a["light"] - b["light"]) > 0.02:
            return False
        if np.linalg.norm(d) > 7 * h + 0.25 * max(a["s"][0], b["s"][0]) or not (close(a["u"], b["u"]) and close(a["n"], b["n"])):
            return False
        if abs(d @ a["n"]) > 0.004 or not 1.2 * h < abs(d @ a["w"]) < 7 * h:
            return False
        along, diff = abs(d @ a["u"]), abs(a["s"][0] - b["s"][0]) / 2
        return abs(along - diff) < 0.006 or along < 0.006
    for g in groups(bars, same_text):
        if len(g) >= 2:
            cells[g[0]["node"]].append(("bars", len(g), g))

    def same_board(a, b):
        d = b["mid"] - a["mid"]
        return close(a["n"], b["n"], 0.999) and abs(d @ a["n"]) < 0.03 and np.linalg.norm(d) < 0.75 and np.linalg.norm(d) > 0.05
    for g in groups(sheets, same_board):
        if len(g) >= 4:
            cells[g[0]["node"]].append(("blank", len(g), g))
    out = []
    for node, fs in cells.items():
        for kind, n, g in fs:
            mid = np.mean([q["mid"] for q in g], axis=0)
            out.append((node, kind, n, [round(float(x), 2) for x in mid], g[0]["mat"], [round(float(1000 * v), 1) for v in g[0]["s"]]))
    return out


def models(since=None):
    """All that are looked at, or only those that are new or changed `since` a version."""
    found = ASSETS.rglob("*.glb")
    if since:
        said = subprocess.run(["git", "diff", "--name-only", "--diff-filter=d", "-z", since, "--", "client/assets/*.glb"], cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout
        found = [ROOT / n for n in said.split("\0") if n]
    for p in sorted(found):
        if "_lod1" in p.name or "_lod2" in p.name or p.parts[-2] in ("character", "animals"):
            continue
        yield p


def main(names):
    known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {}
    names = list(models(names[1])) if names[:1] == ["--since"] else [Path(n).resolve() for n in names] or models()
    bad = 0
    for p in names:
        key = str(p.relative_to(ASSETS)) if p.is_relative_to(ASSETS) else p.name
        got, allowed = finds(p), known.get(key, {}).get("most", 0)
        if len(got) <= allowed:
            continue
        bad += 1
        print(f"{key}: {len(got)} places look like stand-in print, {allowed} allowed")
        for node, kind, n, at, mat, size in got:
            print(f"    {node}: {n} {kind} at {at}, {mat}, first one {size} mm")
    print(f"{bad} models have stand-in print" if bad else "no stand-in print")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
