"""A ship or a place as one space that rays can be cast through. Needs numpy and embreex (`pip install numpy embreex`).

Metres, +Y up. A `piece` is a run of triangles joined corner to corner inside one named part, such as one book or one pipe.
"""
import json
from pathlib import Path

import numpy as np

import measure

ROOT = Path(__file__).resolve().parents[2]
SHIPS, PLACES = ROOT / "client/assets/ships", ROOT / "client/assets/places"
TOUCH = 0.006
UP = np.array([0.0, 1.0, 0.0])


class Space:
    def __init__(self, T, names, mats, data=None, kind="ship"):
        """T (n,3,3) corners, names and mats per triangle."""
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        self.data, self.kind, self.folder, self.inside = data or {}, kind, None, None
        self.T = T = np.asarray(T, float)
        piece, _ = measure.pieces(T, names)
        order = np.argsort(piece, kind="stable")
        self.T, self.piece, self.mats = T[order], piece[order], np.asarray(mats)[order]
        names = np.asarray(names)[order]
        k = self.count = int(piece.max()) + 1
        self.at = np.searchsorted(self.piece, np.arange(k + 1))
        self.names, self.mat = names[self.at[:-1]], self.mats[self.at[:-1]]
        c = np.cross(self.T[:, 1] - self.T[:, 0], self.T[:, 2] - self.T[:, 0])
        l = np.linalg.norm(c, axis=1)
        self.area, self.n = l / 2, c / np.maximum(l, 1e-20)[:, None]
        self.lo = np.minimum.reduceat(self.T.min(1), self.at[:-1])
        self.hi = np.maximum.reduceat(self.T.max(1), self.at[:-1])
        self.skin = np.add.reduceat(self.area, self.at[:-1])
        self.scene = rtcore_scene.EmbreeScene()
        self._mesh = TriangleMesh(self.scene, self.T.astype("f4"))

    def mine(self, i):
        return slice(self.at[i], self.at[i + 1])

    def points(self, i):
        return np.unique(np.round(self.T[self.mine(i)].reshape(-1, 3), 5), axis=0)

    def size(self, i):
        return self.hi[i] - self.lo[i]

    def label(self, i):
        return f"{self.names[i]}/{self.mat[i]}"

    def cast(self, o, d, far, own=None, skip=None, times=5):
        """First thing each ray meets: triangle (or -1) and distance. `own`: a piece per ray it goes through.
        `skip`: a mask over pieces that every ray goes through."""
        o = np.atleast_2d(np.asarray(o, float)); d = np.broadcast_to(np.asarray(d, float), o.shape)
        far = np.broadcast_to(np.asarray(far, float), len(o)).copy()
        hit, dist = np.full(len(o), -1), far.copy()
        left, run = np.arange(len(o)), np.zeros(len(o))
        for _ in range(times if own is not None or skip is not None else 1):
            if not len(left):
                break
            r = self.scene.run((o[left] + d[left] * run[left, None]).astype("f4"), d[left].astype("f4"), dists=(far[left] - run[left]).astype("f4"), query="INTERSECT", output=True)
            p, t = r["primID"].astype(int), r["tfar"] + run[left]
            met = (p >= 0) & (t <= far[left])
            through = np.zeros(len(left), bool)
            if met.any():
                q = self.piece[np.maximum(p, 0)]
                if own is not None:
                    through |= met & (q == np.asarray(own)[left])
                if skip is not None:
                    through |= met & skip[q]
            good = met & ~through
            hit[left[good]], dist[left[good]] = p[good], t[good]
            run[left[through]] = t[through] + 3e-5
            left = left[through]
            left = left[run[left] < far[left]]
        return hit, dist

    def clear(self, a, b, own=None, skip=None):
        """For each line from a to b: the piece in the way, or -1."""
        a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
        l = np.linalg.norm(b - a, axis=-1)
        h, _ = self.cast(a, (b - a) / np.maximum(l, 1e-9)[:, None], l, own, skip)
        return np.where(h >= 0, self.piece[np.maximum(h, 0)], -1)


def ship(name, inside=None):
    folder = SHIPS / name
    parts = []
    for f in (inside or folder / f"{name}_in.glb", folder / f"{name}_out_lod0.glb"):
        if Path(f).exists():
            P, _, n, m, _, _ = measure.load(f)
            parts.append((P, np.array([("out:" if "_out_" in Path(f).name else "") + x for x in n]), m))
    s = Space(*(np.concatenate(x) for x in zip(*parts)), json.loads((folder / f"{name}.json").read_text()), "ship")
    s.folder, s.inside = folder, Path(inside) if inside else None
    return s


def place(name):
    d = json.loads((PLACES / f"{name}.json").read_text())
    kits, T, N, M = {}, [], [], []
    for s in d["instances"]:
        if s["kit"] not in kits:
            kits[s["kit"]] = measure.load(PLACES / f"{s['kit']}.glb")
        P, _, names, mats, _, _ = kits[s["kit"]]
        t = names == s["piece"]
        for k, f in enumerate(s["xf"]):
            f = np.array(f)
            T.append(P[t] @ f[:9].reshape(3, 3) + f[9:12])
            N.append(np.full(t.sum(), f"{s['piece']}#{k}" + (f"@{s['group']}" if s["group"] else "")))
            M.append(mats[t])
    if d["own"]:
        P, _, names, mats, _, _ = measure.load(PLACES / f"{name}.glb")
        group = d.get("groups", {})
        stand_in = np.array([x.startswith("standin") or group.get(x) == "standin_ship" for x in names])
        stand_in |= np.array([d.get("how", {}).get(x, {}).get("shadow") == "only" for x in names])  # casts a shadow and is never seen
        for q in d["points"]:                                                 # doors and lifts are modelled round their own middle
            if q["moves"]:
                c, n = np.cos(np.radians(q["yaw"])), np.sin(np.radians(q["yaw"]))
                g = names == q["name"]
                P[g] = P[g] @ np.array([[c, 0, n], [0, 1, 0], [-n, 0, c]]).T + np.array(q["origin"])
        T.append(P[~stand_in]); N.append(np.array([f"own:{x}" + (f"@{group[x]}" if x in group else "") for x in names[~stand_in]])); M.append(mats[~stand_in])
    T, N, M = np.concatenate(T), np.concatenate(N), np.concatenate(M)
    p = people(d)
    if len(p) and len(T) > 1_000_000:                                          # a big town: leave out what is far from everybody
        at = T.mean(1)[:, [0, 2]]
        keep = np.ptp(T, axis=1).max(1) > 3
        for q in np.unique(np.round(p[:, [0, 2]] / 4) * 4, axis=0):
            keep |= ((at - q) ** 2).sum(1) < 20 ** 2
        T, N, M = T[keep], N[keep], M[keep]
    return Space(T, N, M, d, "place")


def people(d):
    """Where people go in a place: arrival points, doors, controls, beds and the stops of its residents."""
    return np.array([q["at"] for k in ("points", "spawns") for q in d.get(k, [])] + [x[:3] for q in d.get("residents", []) for x in q["stops"]], float).reshape(-1, 3)
