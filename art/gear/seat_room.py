"""Measures how far behind each ship seat there is room to hang a backpack, for client/gear/pack_stow.gd.

    python art/gear/seat_room.py          writes client/gear/seat_room.json

Run it again when a ship's cabin changes. A seat without room is written as -1, and
its packs are put out of sight. A stool is written as 0, and packs stay on."""
import json
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
# The largest pack (Dray heavy): half its width, how deep it is, and its foot and top above the seat.
HALF, DEEP, LOW, HIGH = 0.25, 0.28, 0.02, 0.68


def triangles(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    out = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or "lod" in ob.name.lower() or ob.name.lower().endswith("col"):
            continue
        ob.data.calc_loop_triangles()
        m = np.array(ob.matrix_world)
        v = np.array([p.co for p in ob.data.vertices]).reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        t = np.array([p.vertices for p in ob.data.loop_triangles], int).reshape(-1, 3)
        out.append(v[t])
    t = np.concatenate(out)
    return np.stack([t[..., 0], t[..., 2], -t[..., 1]], -1)


def points(t, gap=0.03):
    """Points no more than `gap` apart over triangles, near enough to stop a pack."""
    out = [t.reshape(-1, 3)]
    size = np.maximum(np.linalg.norm(t[:, 1] - t[:, 0], axis=1), np.linalg.norm(t[:, 2] - t[:, 0], axis=1))
    for low, high in ((gap, 0.15), (0.15, 0.6), (0.6, 2.4), (2.4, 99)):
        some = t[(size > low) & (size <= high)]
        n = min(200, int(high / gap) + 2)
        u, v = (a.ravel() for a in np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n)))
        u, v = u[u + v <= 1], v[u + v <= 1]
        for w in some:
            p = w[0] + u[:, None] * (w[1] - w[0]) + v[:, None] * (w[2] - w[0])
            out.append(p[(np.abs(p) < 1.5).all(1)])
    return np.concatenate(out)


def room(t, seat):
    back = -np.array(seat["faces"], float)
    back[1] = 0
    back /= np.linalg.norm(back)
    up = np.array([0.0, 1, 0])
    near = (t - np.array(seat["pos"])) @ np.stack([np.cross(up, back), up, back], 1)
    near = near[((near.min(1) < 1) & (near.max(1) > -1)).all(1)]
    p = points(near)
    p = p[(np.abs(p[:, 0]) < HALF) & (p[:, 1] > LOW) & (p[:, 1] < HIGH)]
    if not ((p[:, 2] > 0.05) & (p[:, 2] < 0.55)).any():
        return 0
    for z in np.arange(0.20, 0.62, 0.01):
        if not ((p[:, 2] > z) & (p[:, 2] < z + DEEP)).any():
            return round(float(z), 2)
    return -1


def main():
    out = {}
    for path in sorted((ROOT / "client/assets/ships").glob("*/*_in.glb")):
        ship = path.parent.name
        seats = json.loads((path.parent / f"{ship}.json").read_text())["seats"]
        if path.stem != f"{ship}_in" or not seats:
            continue
        t = triangles(path)
        out[ship] = {s["name"]: room(t, s) for s in seats}
        print(ship, len(seats), "seats, no room behind", sum(v < 0 for v in out[ship].values()), flush=True)
    (ROOT / "client/gear/seat_room.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
