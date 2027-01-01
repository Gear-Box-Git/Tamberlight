#!/usr/bin/env python3
"""Words painted on a ship that read back to front, because the piece they are painted on was mirrored.

    python3 tools/inspect/mirrored.py mastiff [stoat ...]

Builds the ship quickly into a temporary folder from its own scripts, notes where every word is painted, and lists the
triangles that show it with the picture flipped. Your models are not touched. One to two minutes a ship.
"""
import json
import os
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

SHIPS = Path(__file__).resolve().parents[2] / "art/ships"
KIND = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def triangles(path):
    """Of everything with the paint picture on it: corners (n, 3, 3), picture places (n, 3, 2) and the part's name."""
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    g, data = json.loads(b[20:20 + n]), b[28 + n:]

    def read(i):
        a = g["accessors"][i]
        v, t, c = g["bufferViews"][a["bufferView"]], KIND[a["componentType"]], WIDE[a["type"]]
        step = v.get("byteStride") or c * t().itemsize
        raw = np.frombuffer(data, np.uint8, count=step * (a["count"] - 1) + c * t().itemsize, offset=v.get("byteOffset", 0) + a.get("byteOffset", 0))
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], c * t().itemsize), (step, 1))
        return np.ascontiguousarray(rows).view(t).reshape(a["count"], c).astype(float)
    P, U, N = [], [], []
    for node in g["nodes"]:
        for p in g["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            if g["materials"][p["material"]]["name"] != "paint" or "TEXCOORD_0" not in p["attributes"]:
                continue
            i = read(p["indices"]).astype(int).reshape(-1, 3)
            P.append(read(p["attributes"]["POSITION"])[i] + np.array(node.get("translation", (0, 0, 0))))
            U.append(read(p["attributes"]["TEXCOORD_0"])[i])
            N += [node.get("name", "?")] * len(i)
    if not P:
        return np.zeros((0, 3, 3)), np.zeros((0, 3, 2)), np.array([])
    return np.concatenate(P), np.concatenate(U), np.array(N)


def flipped(words, U):
    """[(word, triangle)]: triangles that hold the middle of a word, with the picture turned over on them."""
    a, b, c = U[:, 0], U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
    turn = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
    out = []
    for w, at in words:
        p = np.array(at) - a
        with np.errstate(all="ignore"):
            s, t = (p[:, 0] * c[:, 1] - p[:, 1] * c[:, 0]) / turn, (b[:, 0] * p[:, 1] - b[:, 1] * p[:, 0]) / turn
            out += [(w, int(i)) for i in np.flatnonzero((turn > 1e-12) & (s >= 0) & (t >= 0) & (s + t <= 1))]
    return out


def look(ship):
    os.environ["SHIPKIT_QUICK"] = "1"
    sys.path.insert(0, str(SHIPS))
    import importlib
    from shipkit import mesh, paint
    words, plain = [], paint.Region.text

    def text(self, s, a, b, *more, **named):
        u, v = self.uv(a, b)
        words.append((s, (u, 1 - v)))                                          # the file counts from the top
        return plain(self, s, a, b, *more, **named)
    paint.Region.text = text
    mesh.set_lod(0)
    with tempfile.TemporaryDirectory() as out:
        importlib.import_module(ship + ".ship").build().export(out)
        finds = {}
        for f in sorted(Path(out).glob("*.glb")):
            P, U, N = triangles(f)
            for w, i in flipped(sorted(set(words)), U):
                finds.setdefault((f.stem, str(N[i]), w), []).append(P[i].mean(0).round(1).tolist())
    seen = len({w for w, i in words})
    print(f"{ship}: {seen} different painted words, {sum(map(len, finds.values()))} back to front")
    for (f, part, w), at in finds.items():
        print(f"    {w!r} on {f} {part}, {len(at)} times, first at {at[0]}")
    return len(finds)


if __name__ == "__main__":
    if len(sys.argv) != 2:                      # each ship in a process of its own, because the kit keeps what it painted
        import subprocess
        sys.exit(max((subprocess.call([sys.executable, __file__, s]) for s in sys.argv[1:]), default=0) if sys.argv[1:] else __doc__)
    sys.exit(1 if look(sys.argv[1]) else 0)
