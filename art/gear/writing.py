"""Holds what is written on guns, suits and tools against what it is written on, as art/places/writing.py does for places:

    python art/gear/writing.py            # every model; or name modules: guns_dray cargo

Nothing is exported. Words bent round a tube are left out.
"""
import importlib
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

import kit

STEP = 0.05          # of a letter's height: what lies this much lower than the rest is past an edge
LEAST = 0.0004       # metres
made = kit.Kit.text
found = []


def text(self, words, at, size, mat, side=1, font="Barlow-Bold.ttf", depth=0.0003, rot=None, spacing=1.0):
    ob = made(self, words, at, size, mat, side, font, depth, rot, spacing)
    ob["words"] = words
    turn = rot or (90, 0, 90 * side)
    import math
    m = Euler((math.radians(turn[0]), math.radians(turn[1]), math.radians(turn[2])), "XYZ").to_matrix()
    flat = [m.transposed() @ v.co for v in ob.data.vertices]
    ob["thick"] = max(v.z for v in flat) - min(v.z for v in flat)
    ob["turn"] = [x for r in m for x in r]
    return ob


def export(self, folder, **_):
    deps = bpy.context.evaluated_depsgraph_get()
    verts, faces, lines = [], [], []
    for ob, node in self.parts:
        me = ob.evaluated_get(deps).to_mesh()
        if "move" in ob:
            from mathutils import Matrix
            k = list(ob["move"])
            me.transform(Matrix([k[i:i + 4] for i in range(0, 16, 4)]))
        if "words" in ob:
            lines.append((ob["words"], np.array(list(ob["turn"])).reshape(3, 3), np.array([v.co[:] for v in me.vertices]), ob["thick"], "move" in ob))
        elif not ob.get("ghost"):
            n = len(verts)
            verts += [v.co.copy() for v in me.vertices]
            faces += [[n + i for i in p.vertices] for p in me.polygons]
    tree = BVHTree.FromPolygons(verts, faces)
    for words, m, v, thick, moved in lines:
        local = v @ m
        lo, hi = local.min(0), local.max(0)
        if moved or hi[2] - lo[2] > thick * 1.5 + 1e-4:
            continue
        wide, tall = hi[0] - lo[0], hi[1] - lo[1]
        gap = 0.03 * tall
        xs = np.linspace(lo[0], hi[0], max(3, int(wide / tall) + 1))
        ring = [(x, hi[1] + gap) for x in xs] + [(x, lo[1] - gap) for x in xs] + [(x, y) for x in (lo[0] - gap, hi[0] + gap) for y in (lo[1], (lo[1] + hi[1]) / 2, hi[1])]
        down = []
        for x, y in ring:
            hit = tree.ray_cast(Vector(m @ np.array([x, y, hi[2] + 0.002])), Vector(-m[:, 2]), 0.05)
            down.append(hit[3] - 0.002 if hit[0] is not None else np.inf)
        down = np.array(down)
        rest = np.median(down)
        off = (down > rest + max(LEAST, STEP * tall)).sum() if np.isfinite(rest) else len(down)
        under = (down < -0.0002).sum()
        if off or under or rest > 0.0025:
            found.append(f"{self.name} '{words}' {1000 * tall:.1f} mm high: " + ", ".join(
                x for x in (f"{off} of {len(down)} points past an edge" if off else "", f"{under} sunk" if under else "", f"{1000 * rest:.1f} mm off the surface" if 0.0025 < rest < np.inf else "") if x))
    return 0


if __name__ == "__main__":
    kit.Kit.text, kit.Kit.export = text, export
    here = Path(__file__).parent
    names = sys.argv[1:] or [f.stem for f in sorted(here.glob("*.py")) if ".text(" in f.read_text() and f.stem not in ("kit", "writing", "digits", "badges")]
    sys.argv = sys.argv[:1]
    for n in names:
        before = len(found)
        try:
            runpy.run_path(str(here / f"{n}.py"), run_name="__main__")
        except Exception as e:
            print(f"{n}: {type(e).__name__}: {e}")
        print(f"{n}: {len(found) - before}", flush=True)
        for x in found[before:]:
            print("   ", x, flush=True)
    sys.exit(bool(found))
