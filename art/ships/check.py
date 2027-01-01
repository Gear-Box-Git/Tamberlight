#!/usr/bin/env python3
"""Checks a finished ship folder. Needs only numpy: python art/ships/check.py client/assets/ships/*/

What it proves: the files load, the names match the rules, the ship is the right size and faces
forward, every moving part exists, lift engines balance, detail stays in budget, and a person can
walk from the ground to every room, seat and switch.
"""
import json
import math
import os
import re
import struct
import sys
import numpy as np

BUDGET = {"out_lod0": 260_000, "out_lod1": 60_000, "out_lod2": 12_000, "in": 550_000}
SURFACES = {"out_lod0": 220, "out_lod1": 110, "out_lod2": 60, "in": 200}
SURFACES_SPLIT = 350     # an inside cut up by rooms holds more; what is drawn at once is counted by client/ships/tests/run.gd
DOWN = 11                 # degrees below the horizon a pilot must see, to land by hand
# endings that Godot's importer treats as instructions
GODOT = re.compile(r"[-_$](col|colonly|convcol|convcolonly|rigid|wheel|vehicle|navmesh|occ|occonly|noimp|loop|cycle)$", re.I)
BANNED = re.compile(r"intake|turbofan|ducted|\bfan\b", re.I)
GROUPS = re.compile(r"^(gear|panels|crane|dock|flap_\w+|rudder_\w+|(door|dock)_\w+|hatch_\w+|bay_\w+|drawer_\w+|lift_\w+|stick(_\w+)?|lever_\w+|wheel_\w+|legs|arm|(turret|guard)_\w+|wingtips|lift)$")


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


def by_part(path, glass=True):
    """name -> its triangles, n x 3 x 3, in the ship's axes, as modelled."""
    with open(path, "rb") as f:
        d = f.read()
    n = struct.unpack("<I", d[12:16])[0]
    g, data, out = json.loads(d[20:20+n]), d[28+n:], {}
    def array(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        kind, wide = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]], {"SCALAR": 1, "VEC3": 3}[a["type"]]
        return np.frombuffer(data, kind, a["count"]*wide, v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(-1, wide)
    for name, (at, *_, nd) in nodes(g).items():
        mine = [array(q["attributes"]["POSITION"])[array(q["indices"]).ravel().astype(int)].reshape(-1, 3, 3)+at
                for q in (g["meshes"][nd["mesh"]]["primitives"] if "mesh" in nd else ())
                if glass or not g["materials"][q["material"]]["name"].startswith("glass")]
        if mine:
            out[name] = np.concatenate(mine).astype(float)
    return out


def triangles(path, skip=()):
    """Every solid triangle, n x 3 x 3, leaving out glass and the parts named in skip."""
    out = [t for name, t in by_part(path, glass=False).items() if name not in skip]
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def down_view(tris, eye):
    """How many degrees below the horizon a person sees straight ahead, or -1. A thin frame does not end the view:
    an angle counts if it is clear and so are four fifths of those above it."""
    eye = np.asarray(eye, float)
    t = tris[tris[:, :, 2].min(1) < eye[2]]
    a, e1, e2, w = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0], eye-t[:, 0]
    q, best, clear = np.cross(w, e1), -1.0, 0
    far = (e2*q).sum(1)
    for i in range(90):
        p = np.radians(i/2)
        ray = np.array([0, -np.sin(p), -np.cos(p)])
        h = np.cross(ray, e2)
        det = (e1*h).sum(1)
        det[np.abs(det) < 1e-12] = 1e-12
        u, v = (w*h).sum(1)/det, q @ ray/det
        if not np.any((u >= 0) & (v >= 0) & (u+v <= 1) & (far/det > .15)):
            clear += 1
            if clear >= .8*(i+1):
                best = i/2
    return best


def filled_places(d):
    """Cargo places with something solid in them: {place: [solids]}. The game puts the real crates there, so none may be drawn."""
    out = {}
    for c in d["crates"]:
        g = np.linspace(-.5, .5, 9)*(c["size"]-.12)
        high = np.linspace(.1, c["size"]-.06, 9)               # what lies on the floor does no harm
        p = np.stack(np.meshgrid(g, high, g), -1).reshape(-1, 3)+np.array(c["pos"])
        for s in d["solids"]:
            if s["when"] != "open" and np.any(np.all(np.abs((p-np.array(s["pos"]))@rotmat(s["quat"])) <= np.array(s["half"]), 1)):
                out.setdefault(str(c["pos"]), []).append((s["kind"], s["pos"]))
    return out


def rotmat(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def joined(spans):
    """Sorted (low, high) pairs with those that overlap made one."""
    out = []
    for a, b in spans:
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((float(a), float(b)))
    return out


class Walk:
    """Can a person get there? A 10 cm grid of everywhere they could stand, doors open.
    The server's person is 0.6 m wide. On this grid a gap of 0.7 m always passes and one under 0.6 m never does."""
    CELL, STEP, TALL, HALF = 0.10, 0.42, 1.85, 0.30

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
            v, h = np.array([0, 1.0, 0]) @ m, np.array(s["half"])
            if s["kind"] not in ("floor", "ramp"):         # or a thin rail would slip between the grid's points
                h = np.where(np.abs(v) < .7, np.maximum(h, self.CELL/2+.001), h)
            # only the columns under it
            reach = np.abs(m) @ h+.001
            (i0, i1), (j0, j1) = ((max(0, int(np.ceil((s["pos"][k]-reach[k]-lo[k])/self.CELL))), min(n-1, int(np.floor((s["pos"][k]+reach[k]-lo[k])/self.CELL))))
                                  for k, n in ((0, self.nx), (2, self.nz)))
            if i1 < i0 or j1 < j0:
                continue
            at = (np.arange(i0, i1+1)[:, None]*self.nz+np.arange(j0, j1+1)).ravel()
            p = (o[at]-np.array(s["pos"])) @ m
            near, far = np.full(len(at), -np.inf), np.full(len(at), np.inf)
            for k in range(3):
                if abs(v[k]) < 1e-9:
                    out = np.abs(p[:, k]) > h[k]
                    near[out], far[out] = 1, -1
                else:
                    a, b = (-h[k]-p[:, k])/v[k], (h[k]-p[:, k])/v[k]
                    near, far = np.maximum(near, np.minimum(a, b)), np.minimum(far, np.maximum(a, b))
            for i in np.nonzero(far-near > 1e-6)[0]:
                spans[at[i]].append((float(near[i]), float(far[i])))
        g = d["ground"]
        self.spans = [sorted(s+[(g-1, g)]) for s in spans]
        self.stand = [[float(b) for a, b in s if not any(c < b+self.TALL and e > b+.05 for c, e in s)] for s in self.spans]
        # the same solids with overlaps joined, and the cells a person standing in one covers
        self.block = [joined(s) for s in self.spans]
        self.top = [b[-1][1] for b in self.block]
        self.k = k = int(np.ceil(self.HALF/self.CELL-.01))
        self.offsets = [(a, b) for a in range(-k, k+1) for b in range(-k, k+1) if np.hypot(a, b)*self.CELL <= self.HALF+.005]
        self.disc = [a*self.nz+b for a, b in self.offsets]
        self.seen = set()

    def ok(self, i, j, h):
        lo, hi = h+self.STEP, h+self.TALL
        k = i*self.nz+j
        if self.k <= i < self.nx-self.k and self.k <= j < self.nz-self.k:
            cells = [k+o for o in self.disc]
        else:
            cells = [(i+a)*self.nz+j+b for a, b in self.offsets if 0 <= i+a < self.nx and 0 <= j+b < self.nz]
        for n in cells:
            if self.top[n] > lo:
                for c, e in self.block[n]:
                    if c < hi and e > lo:
                        return False
        return True

    def cell(self, p):
        return int(round((p[0]-self.lo[0])/self.CELL)), int(round((p[2]-self.lo[2])/self.CELL))

    def run(self, start):
        jump = [(np.array(l["foot"]), np.array(l["top"])) for l in self.d["ladders"]]
        jump += [(b, a) for a, b in jump]
        def near(p):
            i, j = self.cell(p)
            r = range(-round(.6/self.CELL), round(.6/self.CELL)+1)
            return [(i+a, j+b, h) for a in r for b in r
                    if 0 <= i+a < self.nx and 0 <= j+b < self.nz
                    for h in self.stand[(i+a)*self.nz+j+b] if abs(h-p[1]) < .5 and self.ok(i+a, j+b, h)]
        todo, no = near(start), set()
        if todo and all(c in self.seen for c in todo):         # every way can be walked back, so it is the same place
            return
        self.seen = set(todo)
        while todo:
            i, j, h = todo.pop()
            nxt = []
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = i+a, j+b
                if 0 <= a < self.nx and 0 <= b < self.nz:
                    nxt += [(a, b, q) for q in self.stand[a*self.nz+b] if abs(q-h) <= self.STEP]
            x, z = self.lo[0]+i*self.CELL, self.lo[2]+j*self.CELL
            for p, q in jump:
                if math.dist((x, .6*h, z), (p[0], .6*p[1], p[2])) < .6:
                    nxt += near(q)
            for c in nxt:
                if c in self.seen or c in no:
                    continue
                if self.ok(*c):
                    self.seen.add(c)
                    todo.append(c)
                else:
                    no.add(c)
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
        most = SURFACES_SPLIT if stem == "in" and any(k.startswith("room_") for k in n) else SURFACES[stem]
        need(prim <= most, f"{stem}: {prim} surfaces, budget {most}")
        for k, v in n.items():
            need(not BANNED.search(k), f"{k}: rockets only, no intakes or fans")
            need(not GODOT.search(k), f"{k}: Godot reads that ending as an instruction, rename it")
            need("rotation" not in v[5] and "scale" not in v[5], f"{k}: parts must not be rotated or scaled")
    parts = {**have.get("in", {}), **have.get("out_lod0", {})}
    if "out_lod0" in have:
        fixed = [v for k, v in have["out_lod0"].items() if v[1] and not k.startswith(("gear_", "door_", "hatch_", "crane", "turret_"))]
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
        for t in d.get("turrets", []):
            need(t["turn"] in parts and t["gun"] in parts, f"{t['name']}: turret parts are missing")
            need(abs(np.dot(t["rest"], t["up"])) < 1e-3, f"{t['name']}: a folded gun must lie level")
            need(t["low"] <= 0 < t["high"] <= math.pi/2+.01, f"{t['name']}: bad tilt limits")
    main = [e for e in d["engines"] if e["kind"] == "main"]
    lift = [e for e in d["engines"] if e["kind"] == "lift"]
    need(main, "no main engines")
    need(all(e["fires"][2] > .8 for e in main), "main engines must fire backwards (+Z)")
    pilots = [s for s in d["seats"] if s["role"] == "pilot"]
    need(pilots, "no pilot seat")
    if pilots and main:
        need(pilots[0]["faces"][2] < -.9, "pilot must face forwards (-Z)")
    if pilots and "in" in have and "out_lod0" in have:
        away = {m["part"] for m in d["motions"] if m["group"] in ("gear", "lift")}
        see = down_view(np.concatenate([triangles(os.path.join(folder, f"{name}_{k}.glb"), away) for k in ("out_lod0", "in")]), pilots[0]["eye"])
        info.append(f"pilot sees {see:.1f} degrees down, straight ahead")
        need(see >= DOWN or "cam_belly" in d["marks"], f"pilot sees only {see:.1f} degrees down straight ahead, needs {DOWN} to land by hand: "
             "raise the eye, lower the dash or nose, or add ship.mark(\"cam_belly\", ...) for a belly camera")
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
        w = Walk(d)
        for e in d["entries"]:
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
