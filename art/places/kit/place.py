"""A place: kit pieces put somewhere, one-off models, things people use, solid boxes and lights.

save() writes three files next to each other in client/assets/places:
  <name>.glb   one-off models (kit pieces live in the kit files)
  <name>.json  what the game client reads to draw the place
  <name>.ron   what the server reads: colliders, points, spawns, volumes, and `opaque`: what hides people (see opaque.py)
"""
import json
import os

import numpy as np

from . import glb, opaque
from .mesh import I3, Mesh, half_size, ry

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../client/assets/places"))
POINT_KINDS = {"door", "lift", "seat", "ladder", "terminal", "bay", "bed", "seam"}
VOLUME_KINDS = {"gravity", "interior", "hall", "job", "pad", "nofly", "keep_clear", "car", "torn"}


def quat(r):
    """Rotation matrix to (x, y, z, w)."""
    m = np.asarray(r, float)
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], np.trace(m)]]) / 3
    w, v = np.linalg.eigh(k)
    q = v[:, -1]
    return q if q[3] >= 0 else -q


def _r(v, n=4):
    return [round(float(x), n) + 0.0 for x in np.ravel(v)]


class Kit:
    """A named set of pieces saved in one .glb: `far` is the distance at which a piece is no longer drawn. `how` may also hold
    `near`, the distance from which it is drawn, and `shadow`: False for none, "only" for a piece that is never seen itself."""

    def __init__(self, name):
        self.name, self.pieces, self.far, self.how = name, {}, {}, {}

    def add(self, name, mesh, far=0.0, **how):
        assert name not in self.pieces, name
        self.pieces[name], self.far[name], self.how[name] = mesh, far, how
        return mesh

    def piece(self, name=None, far=0.0):
        """Decorator: the function fills a fresh Mesh."""
        def deco(fn):
            m = Mesh()
            fn(m)
            self.add(name or fn.__name__, m, far)
            return fn
        return deco

    def save(self, out=OUT):
        os.makedirs(out, exist_ok=True)
        glb.write(f"{out}/{self.name}.glb", self.pieces)


class Place:
    def __init__(self, name, kits=()):
        self.name, self.kits = name, list(kits)
        self.inst, self.own, self.parent, self.how = {}, {}, {}, {}
        self.colliders, self.points, self.spawns, self.volumes = [], [], [], []
        self.lights, self.probes, self.views, self.residents = [], [], [], []
        self.suits = []  # shown on stands
        self.hung = []  # the tops of cords, rods and pipes in a place dug into rock, which a test finds to end in it
        self.signs = []  # the faces of hanging signs: middle, turn, width and height of the words. faults.unread checks that nothing stands before them
        self.round = 0.0  # on a turning wheel: how far under its axle the floor is. The axle runs along X
        self.ship = None  # {"model", "open"}: drawn by a ship's own model, with these door groups open

    # ---- looks -----------------------------------------------------------
    def _find(self, piece):
        for k in self.kits:
            if piece in k.pieces:
                return k, k.pieces[piece]
        raise KeyError(f"no kit piece called {piece}")

    def put(self, piece, at=(0, 0, 0), yaw=0.0, scale=1.0, tint=None, rot=None, solid=True, group=""):
        """Place a kit piece. `tint` multiplies its colours. Groups can be hidden at run time."""
        kit, mesh = self._find(piece)
        r = ry(yaw) if rot is None else np.asarray(rot, float)
        s = np.broadcast_to(np.asarray(scale, float), 3)
        self.inst.setdefault((kit.name, piece, group), []).append((r * s, np.asarray(at, float), tint))
        if solid:
            for c, h, q in mesh.col:
                self.colliders.append((r @ (np.asarray(c) * s) + at, np.asarray(h) * s, r @ q, None))
        return self

    def own_mesh(self, name, mesh, group="", solid=True, far=0.0, shadow=True, indoors=False, near=0.0):
        """A one-off model already in place coordinates. `far` hides it beyond that distance.
        Turn `shadow` off for busy small things, which would otherwise be drawn up to five times. `near` and "only" are as in Kit.
        `indoors` marks walls that reach out past their room, so the planet's glow, which has no shadow, stays off them."""
        if far or near or shadow is not True or indoors:
            self.how[name] = {"far": far, "shadow": shadow, "indoors": indoors} | ({"near": near} if near else {})
        assert name not in self.own, name
        self.own[name], self.parent[name] = mesh, group
        if solid:
            self.colliders += [(c, h, r, None) for c, h, r in mesh.col]
        return self

    # ---- use -------------------------------------------------------------
    def moving(self, name, kind, mesh, at, travel, seconds, yaw=0.0, radius=2.0, use_at=None, rot_deg=0.0):
        """A door or lift. The mesh is built around its own origin, stood at `at`, and slides by
        `travel` (place axes) and turns `rot_deg` about its own +Y as it goes from 0 to 1."""
        self.own[name], self.parent[name] = mesh, ""
        r, at = ry(yaw), np.asarray(at, float)
        for c, h, q in mesh.col:
            self.colliders.append((r @ np.asarray(c) + at, h, r @ q, name))
        self.point(name, kind, at if use_at is None else use_at, radius)
        self.points[-1].update(origin=at, yaw=yaw, travel=travel, turn=rot_deg, seconds=seconds, moves=True)
        return self

    def hull_door(self, name, size, at, travel, seconds):
        """A door that the ship this place is made of (`self.ship`) draws: here it is only solid and can be used."""
        self.point(name, "door", at, 2.0)
        self.points[-1].update(origin=np.asarray(at, float), travel=travel, seconds=seconds, moves=True)
        self.collide(size, np.asarray(at, float) + [0, size[1] / 2, 0], point=name)
        return self

    def point(self, name, kind, at, radius=1.8, yaw=0.0, label=""):
        assert kind in POINT_KINDS, kind
        assert name not in [p["name"] for p in self.points], name
        self.points.append({"name": name, "kind": kind, "at": np.asarray(at, float), "radius": radius, "yaw": yaw,
                            "label": label, "origin": np.zeros(3), "travel": (0, 0, 0), "turn": 0.0, "seconds": 0.0,
                            "moves": False})
        return self

    def spawn(self, name, at, yaw=0.0):
        """Feet position and facing (0 looks along -Z)."""
        self.spawns.append((name, np.asarray(at, float), yaw))
        return self

    def volume(self, name, kind, at, size, down=(0, 0, 0)):
        assert kind in VOLUME_KINDS, kind
        self.volumes.append((name, kind, np.asarray(at, float), np.asarray(size, float) / 2, down))
        return self

    def collide(self, size, at, rot=I3, point=None):
        self.colliders.append((np.asarray(at, float), half_size(size, at), np.asarray(rot, float), point))
        return self

    def resident(self, *stops, body="m", wear="work", dye="#8C8377", speed=1.25):
        """Someone who lives or works here: drawn by client/places/residents.gd, not solid, and not on the server.
        Each stop is (x, y, z, seconds, yaw). They walk from stop to stop and back again for ever, facing `yaw`
        (0 is -Z, 90 is -X) while they stand. A stop of 0 seconds is only a corner. One stop means they stay put.
        body: m, f, m2 or f2 (the 2s are older). wear: work (coverall and boots) or dray (Dray's pressure suit), dyed `dye`."""
        assert wear in ("work", "dray"), wear
        self.residents.append({"stops": [[round(float(v), 3) for v in s] for s in stops], "body": body, "wear": wear, "dye": dye, "speed": speed})

    def suit(self, kind, at, yaw=0.0, near=False, body="m"):
        """A whole suit on a shop's stand: the cloth and the armour that players wear, dressed by client/places/suit_stands.gd.
        Do not bake armour into a place's mesh: its plates only sit right on a person's bones, and floated or sank in.
        kind: maker and weight, such as harrow_medium. at: under the boots. near: people can walk right up to it."""
        self.suits.append({"kind": kind, "at": _r(at), "yaw": round(float(yaw), 2), "near": near, "body": body})

    # ---- light and pictures ----------------------------------------------
    def light(self, at, color="#FFFFFF", energy=1.0, reach=10.0, spot=None, aim=(0, -1, 0), shadow=False, far=60.0, group=""):
        """Point light, or a spot if `spot` (half angle in degrees) is given. It goes out when `group` is hidden."""
        self.lights.append({"at": _r(at), "color": color, "energy": energy, "range": reach, "spot": spot,
                            "aim": _r(aim), "shadow": shadow, "far": far} | ({"group": group} if group else {}))
        return self

    def probe(self, at, size, ambient="#8A9096", energy=0.6, interior=True):
        """Reflections and flat fill light for a room."""
        self.probes.append({"at": _r(at), "size": _r(size), "ambient": ambient, "energy": energy, "interior": interior})
        return self

    def view(self, name, at, look, fov=60.0):
        """A camera used by the capture tool."""
        self.views.append({"name": name, "at": _r(at), "look": _r(look), "fov": fov})
        return self

    # ---- output ----------------------------------------------------------
    def stats(self):
        t = sum(self._find(p)[1].tris() * len(v) for (_, p, _), v in self.inst.items())
        return {"pieces": sum(map(len, self.inst.values())), "tris": t + sum(m.tris() for m in self.own.values()),
                "colliders": len(self.colliders), "points": len(self.points),
                "shadowed": sum(x["shadow"] for x in self.lights), "lights": len(self.lights)}

    def save(self, out=OUT):
        os.makedirs(out, exist_ok=True)
        for c, h, _, point in self.colliders:
            assert min(h) > 0, f"{self.name}: solid box at {_r(c)} {point or ''} has half size {_r(h)}"
        if self.own:  # Godot refuses a model file with nothing in it
            glb.write(f"{out}/{self.name}.glb", self.own)
        inst = []
        for (kit, piece, group), items in self.inst.items():
            inst.append({"kit": kit, "piece": piece, "group": group, "far": self._find(piece)[0].far[piece], **self._find(piece)[0].how[piece],
                         "xf": [_r(np.column_stack([b, a]).T) for b, a, _ in items],
                         "tint": [_tint(t) for *_, t in items] if any(t is not None for *_, t in items) else []})
        doc = {"name": self.name, "own": bool(self.own), "instances": inst, "groups": {n: g for n, g in self.parent.items() if g},
               "how": self.how,
               "points": [{"name": p["name"], "kind": p["kind"], "at": _r(p["at"]), "radius": p["radius"], "label": p["label"],
                           "origin": _r(p["origin"]), "yaw": p["yaw"], "travel": _r(p["travel"]), "turn": p["turn"],
                           "seconds": p["seconds"], "moves": p["moves"]} for p in self.points],
               "lights": self.lights, "probes": self.probes, "views": self.views,
               "spawns": [{"name": n, "at": _r(a), "yaw": y} for n, a, y in self.spawns],
               "colliders": [{"at": _r(c), "half": _r(h), "rot": _r(quat(r), 6), "point": p or ""} for c, h, r, p in self.colliders]}
        if self.hung:
            doc["hung"] = [_r(a) for a in self.hung]
        if self.residents:
            doc["residents"] = self.residents
        if self.suits:
            doc["suits"] = self.suits
        if self.round:
            doc["round"] = self.round
        if self.ship:
            doc["ship"] = self.ship
        with open(f"{out}/{self.name}.json", "w") as f:
            json.dump(doc, f, separators=(",", ":"))
        self._ron(f"{out}/{self.name}.ron")
        print(self.name, self.stats())

    def _ron(self, path):
        v = lambda a, n=4: "(" + ", ".join(repr(x) for x in _r(a, n)) + ")"
        L = ["// Written by art/places. Do not edit by hand.", "(", f'    name: "{self.name}",', "    colliders: ["]
        for c, h, r, p in self.colliders:
            pt = f'Some("{p}")' if p else "None"
            L.append(f"        (at: {v(c)}, half: {v(h)}, rot: {v(quat(r), 6)}, point: {pt}),")
        L += ["    ],", "    points: ["]
        for p in self.points:
            L.append(f'        (name: "{p["name"]}", kind: "{p["kind"]}", at: {v(p["at"])}, radius: {float(p["radius"])}, '
                     f'yaw: {float(p["yaw"])}, origin: {v(p["origin"])}, travel: {v(p["travel"])}, turn: {float(p["turn"])}, '
                     f'seconds: {float(p["seconds"])}),')
        L += ["    ],", "    spawns: ["]
        L += [f'        (name: "{n}", at: {v(a)}, yaw: {float(y)}),' for n, a, y in self.spawns]
        L += ["    ],", "    volumes: ["]
        L += [f'        (name: "{n}", kind: "{k}", at: {v(a)}, half: {v(h)}, down: {v(d)}),' for n, k, a, h, d in self.volumes]
        L += ["    ],", "    opaque: ["]
        for c, h, r, p in opaque.find(self):
            pt = f'Some("{p}")' if p else "None"
            L.append(f"        (at: {v(c)}, half: {v(h)}, rot: {v(quat(r), 6)}, point: {pt}),")
        L += ["    ],"] + ([f"    round: {float(self.round)},"] if self.round else []) + [")"]
        with open(path, "w") as f:
            f.write("\n".join(L) + "\n")


def _tint(t):
    from .mesh import _rgb
    return _r(_rgb(1.0 if t is None else t), 3)
