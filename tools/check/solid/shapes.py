"""What is drawn and what is solid, for one place or one ship, put together as the game does it.

Doors stand open in both, lifts are down, and a ship has its legs out. Everything is in the thing's own axes.
"""
import json
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/check/anim"))
from glb import Model, compose  # noqa: E402

PLACES, SHIPS = ROOT / "client/assets/places", ROOT / "client/assets/ships"


class Boxes:
    """Solid boxes: middle, half size, and a matrix whose columns are the box's own axes."""

    def __init__(self, rows):
        self.at = np.array([r[0] for r in rows], float).reshape(-1, 3)
        self.half = np.array([r[1] for r in rows], float).reshape(-1, 3)
        self.rot = np.array([r[2] for r in rows], float).reshape(-1, 3, 3)
        self.names = [r[3] for r in rows]

    def __len__(self):
        return len(self.at)

    def reach(self):
        return np.einsum("nij,nj->ni", np.abs(self.rot), self.half)


# Copies of the same thing for far away and for shadows.
COPY = re.compile(r"_(far\d*|shade)$")


class Drawn:
    """Triangles, and for each the number of the thing it belongs to."""

    def __init__(self):
        self.tris, self.what, self.names = [], [], []

    def add(self, name, tris):
        if len(tris):
            self.names.append(name)
            self.tris.append(tris)
            self.what.append(np.full(len(tris), len(self.names) - 1))

    def done(self):
        self.tris = np.concatenate(self.tris) if self.tris else np.zeros((0, 3, 3))
        self.what = np.concatenate(self.what) if self.what else np.zeros(0, int)
        return self


def quat(q):
    return compose(np.zeros((1, 3)), np.array([q], float), np.ones((1, 3)))[0, :3, :3]


def about_y(degrees):
    a = np.radians(degrees)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


def about(axis, angle):
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    return quat([*(axis * np.sin(angle / 2)), np.cos(angle / 2)])


def meshes(model):
    """(node, material, triangles in the node's own axes)"""
    g = model.json
    for i, node in enumerate(g["nodes"]):
        if COPY.search(node.get("name", "")):
            continue
        for prim in g["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            if prim.get("mode", 4) != 4:
                continue
            pos = model.accessor(prim["attributes"]["POSITION"])
            order = model.accessor(prim["indices"])[:, 0].astype(int) if "indices" in prim else np.arange(len(pos))
            stuff = g["materials"][prim["material"]].get("name", "") if "material" in prim else ""
            yield i, stuff, pos[order].reshape(-1, 3, 3)


def land(name):
    """How far the open ground lies under the yard of an outpost, metres. 0.2 unless the world's data says otherwise."""
    row = re.search(r'scene: "%s"[^\n]*under: ([\d.]+)' % re.escape(name), (ROOT / "data/world/sites.ron").read_text())
    return float(row[1]) if row else 0.2


def place(name, folder=PLACES):
    """(drawn, solid boxes, spots people start or stand at, doors drawn but not solid)"""
    d = json.loads((folder / f"{name}.json").read_text())
    out, kits = Drawn(), {}

    def kit(file):
        if file not in kits:
            m = kits[file] = {}
            model = Model(folder / f"{file}.glb")
            for i, stuff, tris in meshes(model):
                m.setdefault(model.names[i], []).append((stuff, tris))
        return kits[file]
    for s in d["instances"]:
        if s["group"].startswith("standin"):
            continue
        if COPY.search(s["piece"]):
            continue
        for stuff, tris in kit(s["kit"])[s["piece"]]:
            for f in np.array(s["xf"], float):
                out.add(f"{s['piece']}/{stuff}", tris @ f[:9].reshape(3, 3) + f[9:])
    moves = {p["name"]: p for p in d["points"] if p["moves"]}
    is_open = {n: 0.0 if p["kind"] == "lift" else 1.0 for n, p in moves.items()}
    for n, parts in (kit(name) if d["own"] else {}).items():
        if d["groups"].get(n, "").startswith("standin"):
            continue
        turn, at = np.eye(3), np.zeros(3)
        if n in moves:
            p, o = moves[n], is_open[n]
            turn, at = about_y(p["yaw"] + p["turn"] * o), np.array(p["origin"]) + np.array(p["travel"]) * o
        for stuff, tris in parts:
            out.add(f"{n}/{stuff}", tris @ turn.T + at)
    if "ship" in d:                      # a wreck, drawn by the ship's own model
        model = d["ship"]["model"]
        skin = Model(SHIPS / model / f"{model}_out_lod0.glb")
        at = skin.local(skin.rest)[0].copy()
        for i in skin.order:
            if skin.parent[i] >= 0:
                at[i] = at[skin.parent[i]] @ at[i]
        home = dict(zip(skin.names, at[:, :3, 3]))
        for stem in ("in", "out_lod0"):
            for n, stuff, tris in ship_model(ship_file(model), SHIPS / model / f"{model}_{stem}.glb", lambda g: float(g in d["ship"]["open"] or is_open.get(g, 0.0))):
                tris = wrecked(d["ship"], n, tris, home)
                if len(tris):
                    out.add(f"{n}/{stuff}", tris)
    rows = []
    for i, c in enumerate(d["colliders"]):
        at, rot = np.array(c["at"], float), quat(c["rot"])
        if c["point"]:
            p, o = moves[c["point"]], is_open[c["point"]]
            turn, origin = about_y(p["turn"] * o), np.array(p["origin"], float)
            at, rot = origin + turn @ (at - origin) + np.array(p["travel"]) * o, turn @ rot
        rows.append((at, c["half"], rot, c["point"] or "box {} ({:.1f} x {:.1f} x {:.1f} m)".format(i, *(2 * np.array(c["half"])))))
    # The prison mine stands on the rock of its cave, which is in neither file: two level floors.
    if name == "hale_prison":
        rows += [(np.array([-22.0, top - 0.05, 20.0]), [90.0, 0.05, 70.0], np.eye(3), "the rock") for top in (0.0, -15.0)]
    spots = [s["at"] for s in d["spawns"]] + [p["at"] for p in d["points"]]
    solid = {c["point"] for c in d["colliders"]}
    hollow = [n for n in moves if n not in solid and d["own"] and n in kit(name)]
    return out.done(), Boxes(rows), np.array(spots, float).reshape(-1, 3), hollow


def wrecked(ship, name, tris, home):
    """Triangles of a ship's part as they lie in a wreck: torn open, lost or lying by itself, and the ship on her side."""
    def turned(x):
        return quat(x.get("turn", (0, 0, 0, 1))), np.array(x.get("at", (0, 0, 0)), float)
    lost = next((x for x in ship.get("lost", ()) if x["part"] == name), None)
    if lost:
        if "turn" not in lost:
            return tris[:0]
        turn, at = turned(lost)
        return (tris - home[name]) @ turn.T + at
    for x, y, z, r in ship.get("bites", ()):
        # Big triangles in small ones first: a hole is often less than one wall.
        for _ in range(5):
            big = (np.linalg.norm(tris - np.roll(tris, 1, 1), axis=2).max(1) > 0.3) & (np.linalg.norm(tris.mean(1) - (x, y, z), axis=1) < r + np.linalg.norm(tris - tris.mean(1, keepdims=True), axis=2).max(1))
            if not big.any():
                break
            a, b, c = tris[big].transpose(1, 0, 2)
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            tris = np.concatenate([tris[~big]] + [np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        tris = tris[np.linalg.norm(tris.mean(1) - (x, y, z), axis=1) > r]
    turn, at = turned(ship)
    return tris @ turn.T + at


def ship_model(d, path, values):
    """Moves each part the way client/ships/ship_model.gd does."""
    model = Model(path)
    parts = {}
    for m in d["motions"]:
        parts.setdefault(m["part"], []).append(m)
    local = model.local(model.rest)[0]
    for i, n in enumerate(model.names):
        if n not in parts:
            continue
        at, turn = model.rest[0][0, i].copy(), np.eye(3)
        for m in parts[n]:
            v = (values(m["group"]) - m["start"]) / max(m["end"] - m["start"], 1e-6)
            by = m["amount"] * (np.clip(v, 0, 1) - m["rest"])
            if m["kind"] == "turn":
                turn = turn @ about(m["axis"], by)
            else:
                at += np.array(m["axis"]) * by
        local[i, :3, :3], local[i, :3, 3] = turn, at
    world = local.copy()
    for i in model.order:
        if model.parent[i] >= 0:
            world[i] = world[model.parent[i]] @ local[i]
    for i, stuff, tris in meshes(model):
        yield model.names[i], stuff, tris @ world[i, :3, :3].T + world[i, :3, 3]


def ship_file(name, folder=SHIPS):
    return json.loads((folder / name / f"{name}.json").read_text())


def ship(name, folder=SHIPS):
    """As `place`, standing on level ground."""
    d = ship_file(name, folder)
    groups = {x["group"] for x in d["doors"]}
    out = Drawn()
    for stem in ("in", "out_lod0"):
        path = folder / name / f"{name}_{stem}.glb"
        if path.exists():
            for n, stuff, tris in ship_model(d, path, lambda g: 1.0 if g in groups or g == "gear" else 0.0):
                out.add(f"{n}/{stuff}", tris)
    rows = [(s["pos"], s["half"], quat(s["quat"]), f"{s['kind']} {i}") for i, s in enumerate(d["solids"]) if s.get("when") != "shut"]
    done = out.done()
    lo, hi = done.tris.min((0, 1)) - 3, done.tris.max((0, 1)) + 3
    rows.append((((lo + hi) / 2 * [1, 0, 1] + [0, d["ground"] - 1, 0]), (hi - lo) / 2 * [1, 0, 1] + [0, 1, 0], np.eye(3), "ground"))
    spots = [e["pos"] for e in d["entries"]] + [s["pos"] for s in d["seats"]] + [x["pos"] for x in d["doors"]]
    spots += [((np.array(r["min"]) + r["max"]) / 2) * [1, 0, 1] + [0, r["min"][1], 0] for r in d["rooms"]]
    spots += [p for l in d["ladders"] for p in (l["foot"], l["top"])]
    shut = {s["door"] for s in d["solids"] if s.get("when") == "shut"}
    hollow = [x["name"] for x in d["doors"] if x["name"] not in shut]
    return done, Boxes(rows), np.array(spots, float).reshape(-1, 3), hollow


def hull(name, folder=SHIPS):
    """The outside as it flies: everything shut, legs in. A list of (part, triangles)."""
    d = ship_file(name, folder)
    return [(f"{n}/{s}", t) for n, s, t in ship_model(d, folder / name / f"{name}_out_lod0.glb", lambda g: 0.0)]


def ship_size(name):
    """Length, height and width that the server uses."""
    text = (ROOT / f"data/ships/{name}.ron").read_text()
    return [float(v) for v in re.search(r"size:\s*\(([^)]*)\)", text)[1].split(",")]
