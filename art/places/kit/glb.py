"""Write meshes to a binary glTF file. Materials are written by name with a plain fallback colour;
the game swaps in the full material from materials.json by that name."""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from .materials import MATERIALS, fallback

sys.path.insert(1, str(Path(__file__).resolve().parents[3] / "tools/inspect"))
import level  # noqa: E402


def write(path, meshes):
    """meshes: dict of node name -> Mesh. Every node sits at the origin."""
    buf, views, acc, gm, nodes, mats = bytearray(), [], [], [], [], {}

    def accessor(a, ctype, typ, target, norm=False, minmax=False):
        while len(buf) % 4:
            buf.append(0)
        views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": a.nbytes, "target": target})
        buf.extend(a.tobytes())
        d = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": typ}
        if norm:
            d["normalized"] = True
        if minmax:
            d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(d)
        return len(acc) - 1

    for name, m in meshes.items():
        prims = []
        for mat, (p, n, uv, c, i) in sorted(m.packed().items()):
            if mat not in MATERIALS and not mat.startswith("print_"):
                raise KeyError(f"{name}: unknown material {mat}")
            raw = np.zeros(len(p), dtype=[("p", "<f4", 3), ("n", "<f4", 3), ("u", "<f4", 2), ("c", "u1", 4)])
            raw["p"], raw["n"], raw["u"] = p, n, uv
            raw["c"][:, :3], raw["c"][:, 3] = np.round(c * 255), 255
            raw, inv = np.unique(raw, return_inverse=True)
            i = inv.reshape(-1)[i].reshape(-1)
            small = len(raw) < 65536
            prims.append({
                "attributes": {
                    "POSITION": accessor(np.ascontiguousarray(raw["p"]), 5126, "VEC3", 34962, minmax=True),
                    "NORMAL": accessor(np.ascontiguousarray(raw["n"]), 5126, "VEC3", 34962),
                    "TEXCOORD_0": accessor(np.ascontiguousarray(raw["u"]), 5126, "VEC2", 34962),
                    "COLOR_0": accessor(np.ascontiguousarray(raw["c"]), 5121, "VEC4", 34962, norm=True)},
                "indices": accessor(i.astype("<u2" if small else "<u4"), 5123 if small else 5125, "SCALAR", 34963),
                "material": mats.setdefault(mat, len(mats))})
        gm.append({"name": name, "primitives": prims})
        nodes.append({"name": name, "mesh": len(gm) - 1})
    while len(buf) % 4:
        buf.append(0)
    doc = {"asset": {"version": "2.0", "generator": "tamberlight places kit"}, "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": gm,
           "materials": [fallback(m) for m in mats], "accessors": acc, "bufferViews": views,
           "buffers": [{"byteLength": len(buf)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(buf)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(buf), b"BIN\0") + bytes(buf))
    level.lift(path)                    # no two colours in one plane: they flicker
