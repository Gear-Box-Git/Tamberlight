#!/usr/bin/env python3
"""Checks a finished ship folder. Needs only numpy: python art/ships/check.py client/assets/ships/*/

What it proves: the files load, the names match the rules, the ship is the right size and faces
forward, every moving part exists, lift engines balance, detail stays in budget, and a person can
walk from the ground to every room, seat and switch.
"""
import json
import os
import re
import struct
import sys
import numpy as np

BUDGET = {"out_lod0": 260_000, "out_lod1": 60_000, "out_lod2": 12_000, "in": 320_000}
SURFACES = {"out_lod0": 220, "out_lod1": 110, "out_lod2": 60, "in": 200}
# endings that Godot's importer treats as instructions
GODOT = re.compile(r"[-_$](col|colonly|convcol|convcolonly|rigid|wheel|vehicle|navmesh|occ|occonly|noimp|loop|cycle)$", re.I)
BANNED = re.compile(r"intake|turbofan|ducted|\bfan\b", re.I)
GROUPS = re.compile(r"^(gear|panels|crane|dock|flap_\w+|rudder_\w+|door_\w+|hatch_\w+|bay_\w+|lift_\w+|stick(_\w+)?|lever_\w+|wheel_\w+|legs|arm|turret_\w+|wingtips|lift)$")


def load(path):
    with open(path, "rb") as f:
        d = f.read()
    magic, _, _ = struct.unpack("<4sII", d[:12])
    assert magic == b"glTF", f"{path} is not a glb"
    n = struct.unpack("<I", d[12:16])[0]
    return json.loads(d[20:20+n])


def nodes(g):
    """name -> (world position, primitives, triangles, bounds). Ship nodes carry no rotation or scale."""
    out = {}
    def go(i, base):
        nd = g["nodes"][i]
        p = base+np.array(nd.get("translation", (0, 0, 0)))
        tri, prim, lo, hi = 0, 0, np.full(3, np.inf), np.full(3, -np.inf)
        if "mesh" in nd:
            for q in g["meshes"][nd["mesh"]]["primitives"]:
                a = g["accessors"][q["attributes"]["POSITION"]]
                tri += g["accessors"][q["indices"]]["count"]//3
                prim += 1
                lo, hi = np.minimum(lo, a["min"]), np.maximum(hi, a["max"])
        out[nd["name"]] = (p, prim, tri, lo+p, hi+p, nd)
        for c in nd.get("children", ()):
            go(c, p)
    for r in g["scenes"][g.get("scene", 0)]["nodes"]:
        go(r, np.zeros(3))
    return out


def rotmat(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


class Walk:
    """Can a person get there? A 15 cm grid of everywhere they could stand, doors open."""
    CELL, STEP, TALL, HALF = 0.15, 0.42, 1.85, 0.22

    def __init__(self, d):
        self.d = d
        r = d["rooms"]
        pts = [e["pos"] for e in d["entries"]]+[x["min"] for x in r]+[x["max"] for x in r]
        lo, hi = np.min(pts, 0)-1.0, np.max(pts, 0)+1.0
        self.lo = lo
        self.nx, self.nz = (int((hi[k]-lo[k])/self.CELL)+1 for k in (0, 2))
        X, Z = np.meshgrid(lo[0]+self.CELL*np.arange(self.nx), lo[2]+self.CELL*np.arange(self.nz), indexing="ij")
        spans = [[] for _ in range(self.nx*self.nz)]
        o = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1)
        for s in d["solids"]:
            if s["door"] and s["when"] == "shut":
                continue
            m = rotmat(s["quat"])
            p, v, h = (o-np.array(s["pos"])) @ m, np.array([0, 1.0, 0]) @ m, np.array(s["half"])
            near, far = np.full(len(o), -np.inf), np.full(len(o), np.inf)
            for k in range(3):
                if abs(v[k]) < 1e-9:
                    out = np.abs(p[:, k]) > h[k]
                    near[out], far[out] = 1, -1
                else:
                    a, b = (-h[k]-p[:, k])/v[k], (h[k]-p[:, k])/v[k]
                    near, far = np.maximum(near, np.minimum(a, b)), np.minimum(far, np.maximum(a, b))
            for i in np.nonzero(far-near > 1e-6)[0]:
                spans[i].append((near[i], far[i]))
        g = d["ground"]
        self.spans = [sorted(s+[(g-1, g)]) for s in spans]
        self.stand = [[b for a, b in s if not any(c < b+self.TALL and e > b+.05 for c, e in s)] for s in self.spans]
        self.seen = set()

    def ok(self, i, j, h):
        k = int(np.ceil(self.HALF/self.CELL-.01))
        for di in range(-k, k+1):
            for dj in range(-k, k+1):
                if np.hypot(di, dj)*self.CELL > self.HALF+.02:
                    continue
                a, b = i+di, j+dj
                if 0 <= a < self.nx and 0 <= b < self.nz:
                    if any(c < h+self.TALL and e > h+self.STEP for c, e in self.spans[a*self.nz+b]):
                        return False
        return True

    def cell(self, p):
        return int(round((p[0]-self.lo[0])/self.CELL)), int(round((p[2]-self.lo[2])/self.CELL))

    def run(self, start):
        jump = [(np.array(l["foot"]), np.array(l["top"])) for l in self.d["ladders"]]
        jump += [(b, a) for a, b in jump]
        def near(p):
            i, j = self.cell(p)
            return [(i+a, j+b, h) for a in range(-4, 5) for b in range(-4, 5)
                    if 0 <= i+a < self.nx and 0 <= j+b < self.nz
                    for h in self.stand[(i+a)*self.nz+j+b] if abs(h-p[1]) < .5 and self.ok(i+a, j+b, h)]
        todo = near(start)
        self.seen.update(todo)
        while todo:
            i, j, h = todo.pop()
            nxt = []
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = i+a, j+b
                if 0 <= a < self.nx and 0 <= b < self.nz:
                    nxt += [(a, b, q) for q in self.stand[a*self.nz+b] if abs(q-h) <= self.STEP]
            here = np.array([self.lo[0]+i*self.CELL, h, self.lo[2]+j*self.CELL])
            for p, q in jump:
                if np.linalg.norm((here-p)*(1, .6, 1)) < .6:
                    nxt += near(q)
            for c in nxt:
                if c not in self.seen and self.ok(*c):
                    self.seen.add(c)
                    todo.append(c)
        self.pts = np.array([(self.lo[0]+i*self.CELL, h, self.lo[2]+j*self.CELL) for i, j, h in self.seen]).reshape(-1, 3)

    def reaches(self, p, flat, up=1.6):
        if not len(self.pts):
            return False
        d = self.pts-np.array(p)
        return bool(np.any((np.hypot(d[:, 0], d[:, 2]) < flat) & (-d[:, 1] < up) & (-d[:, 1] > -.6)))


def check(folder):
    bad, info = [], []
    def need(ok, msg):
        if not ok:
            bad.append(msg)
    name = os.path.basename(os.path.abspath(folder))
    with open(os.path.join(folder, name+".json")) as f:
        d = json.load(f)
    have = {}
    for stem in ("out_lod0", "out_lod1", "out_lod2", "in"):
        p = os.path.join(folder, f"{name}_{stem}.glb")
        if not os.path.exists(p):
            bad.append(f"missing {name}_{stem}.glb")
            continue
        n = have[stem] = nodes(load(p))
        tri, prim = sum(v[2] for v in n.values()), sum(v[1] for v in n.values())
        info.append(f"{stem} {tri} tris, {prim} surfaces, {os.path.getsize(p)/1e6:.1f} MB")
        need(tri <= BUDGET[stem], f"{stem}: {tri} triangles, budget {BUDGET[stem]}")
        need(prim <= SURFACES[stem], f"{stem}: {prim} surfaces, budget {SURFACES[stem]}")
        for k, v in n.items():
            need(not BANNED.search(k), f"{k}: rockets only, no intakes or fans")
            need(not GODOT.search(k), f"{k}: Godot reads that ending as an instruction, rename it")
            need("rotation" not in v[5] and "scale" not in v[5], f"{k}: parts must not be rotated or scaled")
    parts = {**have.get("in", {}), **have.get("out_lod0", {})}
    if "out_lod0" in have:
        fixed = [v for k, v in have["out_lod0"].items() if v[1] and not k.startswith(("gear_", "door_", "hatch_", "crane"))]
        lo, hi = np.min([v[3] for v in fixed], 0), np.max([v[4] for v in fixed], 0)
        L = hi[2]-lo[2]
        need(abs(L-d["length"]) <= .02*d["length"], f"length is {L:.2f} m, should be {d['length']} m")
        info.append(f"size {hi[0]-lo[0]:.1f} x {hi[1]-lo[1]:.1f} x {L:.1f} m")
        for m in d["motions"]:
            need(m["part"] in parts, f"motion for missing part {m['part']}")
            need(GROUPS.match(m["group"]), f"unknown motion group {m['group']}")
            if m["group"] in ("flap_left", "flap_right") and m["kind"] == "turn":
                need(m["axis"][0]*m["amount"] <= 0, f"{m['part']}: a positive flap value must lift the trailing edge, use a negative turn")
            need(0 <= m["start"] < m["end"] <= 1, f"{m['part']}: bad start or end")
    main = [e for e in d["engines"] if e["kind"] == "main"]
    lift = [e for e in d["engines"] if e["kind"] == "lift"]
    need(main, "no main engines")
    need(all(e["fires"][2] > .8 for e in main), "main engines must fire backwards (+Z)")
    pilots = [s for s in d["seats"] if s["role"] == "pilot"]
    need(pilots, "no pilot seat")
    if pilots and main:
        need(pilots[0]["faces"][2] < -.9, "pilot must face forwards (-Z)")
    need(d["flies"] and set(d["flies"]) <= {"wings", "vtol"}, "flies must list wings, vtol or both")
    if "vtol" in d["flies"]:
        need(lift, "VTOL ship without lift engines")
        if lift:
            w = np.array([e["thrust"]*e["fires"][1] for e in lift])
            c = (np.array([e["pos"] for e in lift])*w[:, None]).sum(0)/w.sum()
            need(all(e["fires"][1] < -.7 for e in lift), "lift engines must fire downwards")
            need(np.hypot(c[0], c[2]) < .02*d["length"], f"lift is off balance by x {c[0]:.2f}, z {c[2]:.2f} m")
    feet = np.array([g["pos"] for g in d["gear"]])
    need(len(feet) >= 3, "needs three or more feet on the ground")
    if len(feet) >= 3:
        need(np.ptp(feet[:, 1]) < .02 and abs(feet[0][1]-d["ground"]) < .02, "feet do not sit on the ground line")
        need(feet[:, 2].min() < 0 < feet[:, 2].max() and feet[:, 0].min() < 0 < feet[:, 0].max(), "ship would tip over on its gear")
    names = {r["name"] for r in d["rooms"]} | {"outside"}
    for x in d["doors"]:
        need(set(x["joins"]) <= names, f"{x['name']} joins an unknown room")
        need(x["size"][0] >= .8 and x["size"][1] >= 1.95, f"{x['name']} is too small for a suited person")
        need(any(m["group"] == x["group"] for m in d["motions"]), f"{x['name']} has no moving part")
    for r in d["rooms"]:
        need(r["max"][1]-r["min"][1] >= 2.05, f"{r['name']}: ceiling too low")
    need(d["entries"], "no way in")
    if d["entries"]:
        for e in d["entries"]:
            w = Walk(d)
            w.run(e["pos"])
            miss = [r["name"] for r in d["rooms"] if not len(w.pts) or not np.any(
                np.all((w.pts > np.array(r["min"])-(0, .3, 0)) & (w.pts < np.array(r["max"])), 1))]
            miss += [s["name"] for s in d["seats"] if not w.reaches(s["pos"], .9)]
            miss += [t["name"] for t in d["terms"] if not w.reaches(t["pos"], t["reach"], 2.1)]
            need(not miss, f"cannot walk from {e['name']} to: {', '.join(miss)}")
            info.append(f"{e['name']}: {len(w.seen)*w.CELL**2:.0f} m2 walkable")
    return bad, info


def main(folders):
    failed = 0
    for f in folders:
        bad, info = check(f)
        print(f"{os.path.basename(os.path.abspath(f))}: {'FAIL' if bad else 'ok'}")
        for i in info:
            print("   ", i)
        for b in bad:
            print("  !", b)
        failed += bool(bad)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
