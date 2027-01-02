"""Every mix of armour on every one of the game's people, in every pose they are seen in, with each part put
where the game itself puts it.

    python art/gear/check_posed.py                 the whole of it: runs Godot for the poses, then about five minutes
    python art/gear/check_posed.py --short         with the poses kept in posed_short.json: needs no Godot
    python art/gear/check_posed.py --keep          rewrite posed_short.json.gz, after the poses or the code that hangs armour change
    python art/gear/check_posed.py [--short] --accept   write what is found now into posed_known.json
    python art/gear/check_posed.py --poses F       with poses already written by client/gear/dev/posed.gd

Slots can only reach their neighbours (NEAR), so trying every pair of neighbouring pieces tries every mix. Third
parties only count where they move something: a helmet and a chest plate push the shoulder plates aside, so a pair
with arms is tried with the plates where its own helmet or chest leaves them, alone and with the widest other one on. A pack is no heavier than its chest, and the powered suit is only worn whole.

A fault is one piece more than SINK inside another where it can be seen: a ray from the place must get away past
both pieces and the suit. Joints of one slot's own parts are made to overlap and are not looked at.

The faults that are left are listed with their depths in posed_known.json. The check fails on a mix that is not
in the list, or that has grown deeper by more than GREW.
"""
import argparse
import gzip
import itertools
import json
import os
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import bpy  # noqa: F401  first: it provides mathutils
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_worn import ARMOUR, PEOPLE, ROOT, glb, square  # noqa: E402

SHORT = Path(__file__).resolve().parent / "posed_short.json.gz"
MAKERS = ("harrow", "ostrell", "reefwright", "calloway", "dray")
WEIGHTS = ("light", "medium", "heavy")
SETS = [f"{m}_{w}" for m in MAKERS for w in WEIGHTS] + ["ostrell_powered"]
SLOTS = ("helmet", "chest", "arms", "legs", "boots", "pack")
WIDEST_HELMET, WIDEST_CHEST = "calloway_heavy", "harrow_heavy"  # as in posed.gd
NEAR = [("helmet", "chest"), ("helmet", "arms"), ("helmet", "pack"), ("chest", "arms"), ("chest", "legs"),
        ("chest", "pack"), ("arms", "pack"), ("arms", "boots"), ("legs", "boots"), ("legs", "pack")]
# How far one piece may sink into another before it shows, and cloth may stand proud of a plate.
SINK, CLOTH = 0.005, 0.004
# How much deeper a known fault may measure before it counts as new: rounding, and another machine's sums.
GREW = 0.003
KNOWN = Path(__file__).resolve().parent / "posed_known.json"
IDENTITY = np.eye(4)


def allowed(a, one, b, two):
    """Whether the wearing rules let these two be on one person."""
    if "ostrell_powered" in (one, two):
        return one == two
    if (a, b) == ("chest", "pack"):
        return WEIGHTS.index(two.split("_")[1]) <= WEIGHTS.index(one.split("_")[1])
    return True


class Part:
    """One node of one piece, in the node's own space."""

    def __init__(self, name, v, n, f):
        self.name, self.v, self.n, self.f = name, v, n, f
        self.low, self.high = v.min(0), v.max(0)
        self.corners = np.array(list(itertools.product(*zip(self.low, self.high))))
        tri = v[f]
        self.tri_low, self.tri_high = tri.min(1), tri.max(1)
        self._tree = None

    @property
    def tree(self):
        if self._tree is None:
            self._tree = BVHTree.FromPolygons(self.v.tolist(), self.f.tolist())
        return self._tree


def piece(set_name, slot):
    doc, read = glb(ARMOUR / f"{set_name}_{slot}.glb")
    out = []
    # A node's own meshes, and those of children that the game does not move by themselves.
    def gather(i, at, into):
        node = doc["nodes"][i]
        if "mesh" in node:
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                p = read(part["attributes"]["POSITION"]) + at
                into[0].append(p)
                into[1].append(read(part["attributes"]["NORMAL"]))
                into[2].append(read(part["indices"]).reshape(-1, 3).astype(int) + into[3])
                into[3] += len(p)
        for c in node.get("children", ()):
            gather(c, at + np.array(doc["nodes"][c].get("translation", (0, 0, 0))), into)

    def walk(i):
        node = doc["nodes"][i]
        name = node.get("name", "").split(".")[0]
        if name in PARTS:
            into = [[], [], [], 0]
            gather(i, np.zeros(3), into)
            if into[3]:
                out.append(Part(name, *(np.concatenate(x) for x in into[:3])))
        else:
            for c in node.get("children", ()):
                walk(c)

    for i in doc["scenes"][0]["nodes"]:
        walk(i)
    return out


PARTS = {"head", "chest", "spine", "hips", "hose"} | {f"{p}_{s}" for p in ("shoulder", "upper_arm", "forearm", "hand", "thigh", "knee", "shin", "foot") for s in "lr"}


def soft(body):
    """The pressure suit, its neck ring and the gloves, ready to bend, and the head for helmets."""
    out = {}
    for file, wanted in ((f"suit_dray_{body}", ("suit_pressure", "gloves", "ring_neck")), (body, ("skin_head",))):
        doc, read = glb(PEOPLE / f"{file}.glb")
        skin = doc["skins"][0]
        binds = read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        names = [doc["nodes"][j]["name"] for j in skin["joints"]]
        for node in doc["nodes"]:
            if node.get("name") in wanted and "mesh" in node:
                held = [[], [], [], [], 0]
                for part in doc["meshes"][node["mesh"]]["primitives"]:
                    at = part["attributes"]
                    p = read(at["POSITION"])
                    for into, new in zip(held, (np.c_[p, np.ones(len(p))], read(at["JOINTS_0"]).astype(int), read(at["WEIGHTS_0"]),
                                                read(part["indices"]).reshape(-1, 3).astype(int) + held[4])):
                        into.append(new)
                    held[4] += len(p)
                out[node["name"]] = (*(np.concatenate(x) for x in held[:4]), names, binds)
    return out


# Filled in before the workers are forked.
POSES, PIECES, SOFT = {}, {}, {}


def load(poses):
    POSES.clear()
    POSES.update(poses)
    for s, slot in itertools.product(SETS, SLOTS):
        PIECES[s, slot] = piece(s, slot)
    for body in poses["people"]:
        SOFT[body] = soft(body)


def bones_of(body, pose, pack=None):
    one = POSES["people"][body]["poses"][pose]
    bones = one["bones"]
    if pack:
        bones = {**bones, **one["wide"].get(str(POSES["widths"][pack]), {})}
    return bones


def bend(body, pose, names=("suit_pressure", "gloves", "ring_neck"), pack=None):
    bones = bones_of(body, pose, pack)
    out, faces, base = [], [], 0
    for name in names:
        if name not in SOFT[body]:
            continue
        p, joints, weights, f, jnames, binds = SOFT[body][name]
        skin = np.stack([square(bones[n]) @ b for n, b in zip(jnames, binds)])
        out.append(np.einsum("vj,vjab,vb->va", weights, skin[joints], p)[:, :3])
        faces.append(f + base)
        base += len(p)
    return np.concatenate(out), np.concatenate(faces)


def matrix(body, pose, set_name, slot, part, outfit="", pack=None, leans=0.0):
    """Where a node of a piece is, in the skeleton's space. A pack also leans by `leans`."""
    one = POSES["people"][body]["poses"][pose]
    bone, at = POSES["people"][body]["place"][slot if slot in ("helmet", "pack") else ""][part]
    if part.startswith("shoulder"):
        now = one["caps"][set_name][outfit][part] if outfit else one["plain"][part]
        return square(now) @ square(at)
    at = square(bones_of(body, pose, pack)[bone]) @ square(at)
    return at @ leaning(leans) if leans and slot == "pack" and part == "chest" else at


# PackRide.TOP, which packs lean about.
TOP = np.array((0, 0.33, 0.13))


def leaning(by):
    """A pack that leans this many radians away from the belt, in its own space."""
    c, s = np.cos(-by), np.sin(-by)
    m = np.eye(4)
    m[1:3, 1:3] = ((c, -s), (s, c))
    m[:3, 3] = TOP - m[:3, :3] @ TOP
    return m


def lean(body, pose, chest, pack):
    """How far a pack leans beside this chest plate, or beside the one that pushes it furthest."""
    leans = POSES["people"][body]["poses"][pose]["leans"]
    if chest:
        return leans[chest].get(pack, 0.0)
    return max(leans[s].get(pack, 0.0) for s in SETS if allowed("chest", s, "pack", pack))


def swung(body, pose, part, outfit=""):
    """Harrow's hoses as their shader bends them, standing still."""
    pack, way = HOSES[part]
    pushes = POSES["people"][body]["poses"][pose]["hose"][pack]
    pushes = np.array(pushes.get(outfit, pushes[""]))  # right, then left
    v = part.v
    at = np.c_[np.abs(v[:, 0]), v[:, 1:]]
    run = way[1:] - way[:-1]
    t = np.clip(((at[:, None] - way[:-1]) * run).sum(2) / (run * run).sum(1), 0, 1)
    off = np.linalg.norm(at[:, None] - way[:-1] - run * t[:, :, None], axis=2)
    near = off.argmin(1)
    t = t[np.arange(len(v)), near][:, None]
    mine = pushes[np.where(v[:, 0] > 0, 0, 1)]
    a, b, c, d = (mine[np.arange(len(v)), np.clip(near + i, 0, len(way) - 1)] for i in (-1, 0, 1, 2))
    push = b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
    return Part("hose", v + push, part.n, part.f)


HOSES = {}


def hose_ends():
    for (set_name, slot), parts in PIECES.items():
        for part in parts:
            if part.name == "hose":
                doc, _ = glb(ARMOUR / f"{set_name}_{slot}.glb")
                way = sorted((n["name"], n.get("translation", (0, 0, 0))) for n in doc["nodes"] if n.get("name", "").startswith("hose_way_"))
                HOSES[part] = (set_name, np.array([p for _, p in way]))


def move(m, v):
    return v @ m[:3, :3].T + m[:3, 3]


def inside(part, other, into, low, high):
    """Corners of `part` that cross `other` and lie behind its surface, deepest first. `into` takes part's space to
    other's; low and high bound part, in other's space."""
    keep = np.flatnonzero(((other.tri_high >= low - 0.06) & (other.tri_low <= high + 0.06)).all(1))
    if not len(keep):
        return []
    sub = BVHTree.FromPolygons(other.v.tolist(), other.f[keep].tolist())
    v = move(into, part.v)
    tri = v[part.f]
    box_low, box_high = other.tri_low[keep].min(0), other.tri_high[keep].max(0)
    near_faces = np.flatnonzero(((tri.max(1) >= box_low) & (tri.min(1) <= box_high)).all(1))
    if not len(near_faces):
        return []
    mine = BVHTree.FromPolygons(v.tolist(), part.f[near_faces].tolist())
    hits = mine.overlap(sub)
    if not hits:
        return []
    out = []
    for i in np.unique(part.f[near_faces[[h[0] for h in hits]]]):
        p = Vector(v[i].tolist())
        near, normal, _, far = sub.find_nearest(p, 0.06)
        if near and far > SINK and (near - p).dot(normal) > 0.7 * far:
            out.append((far, int(i), tuple(near)))
    # And the other way: its corners behind this one's surface.
    back = np.linalg.inv(into)
    for i in np.unique(other.f[keep[[h[1] for h in hits]]]):
        p = Vector(move(back, other.v[i:i + 1])[0].tolist())
        near, normal, _, far = part.tree.find_nearest(p, 0.06)
        if near and far > SINK and (near - p).dot(normal) > 0.7 * far:
            out.append((far, int(i), tuple(other.v[i])))
    return sorted(out, reverse=True)


def sphere(n=48):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    r = np.sqrt(1 - z * z)
    a = i * 2.39996
    return [Vector((r[k] * np.cos(a[k]), r[k] * np.sin(a[k]), z[k])) for k in range(n)]


RAYS = sphere()


def seen(point, trees):
    """Whether some ray from beside this point gets away."""
    for d in RAYS:
        start = point + d * 0.004
        if all(t.ray_cast(start, d, 2.0)[0] is None for t in trees):
            return True
    return False


def plugged(a, b, p):
    """Air hoses are meant to seat in the front of the chest. `p` is in the pack's chest space."""
    return (a, b) == ("chest", "pack") and 0.03 < abs(p[0]) < 0.13 and p[2] < -0.10 and -0.09 < p[1] < 0.07


def outfits_for(a, one, b, two):
    """The outfits (see posed.gd) with which to place the shoulder plates for this pair."""
    hose = b == "pack" and two.startswith("harrow")
    if "arms" not in (a, b):
        # Hoses give way to the helmet.
        return ["", f"h:{one}"] if hose and a == "helmet" else ["", f"b:{WIDEST_CHEST}:{WIDEST_HELMET}"] if hose else [""]
    helmet = one if a == "helmet" else None
    chest = one if a == "chest" else None
    if helmet == "ostrell_powered" or chest == "ostrell_powered" or "ostrell_powered" in (one, two):
        return [f"h:{helmet}" if helmet else f"c:{chest}" if chest else "", "b:ostrell_powered:ostrell_powered"]
    if helmet:
        return [f"h:{helmet}", f"b:{WIDEST_CHEST}:{helmet}"]
    if chest:
        return [f"c:{chest}", f"b:{chest}:{WIDEST_HELMET}"]
    return ["", f"b:{WIDEST_CHEST}:{WIDEST_HELMET}"]


def pairs(job):
    """Every mix of one set's piece in slot a with every set's in slot b."""
    a, b, one = job
    found, cache, cloth = {}, {}, {}
    for two, body in itertools.product(SETS, POSES["people"]):
        if not allowed(a, one, b, two):
            continue
        for pose in POSES["people"][body]["poses"]:
            pack = two if b == "pack" else None
            # Upright and leaning, unless it is known beside which chest plate.
            leans = [lean(body, pose, one, two)] if (a, b) == ("chest", "pack") else [0.0, lean(body, pose, None, two)] if pack else [0.0]
            for outfit, leant in itertools.product(outfits_for(a, one, b, two), sorted(set(leans))):
                shape_a, shape_b = PIECES[one, a], PIECES[two, b]
                for pa, pb in itertools.product(shape_a, shape_b):
                    if outfit.startswith("b:") and not (pa.name.startswith("shoulder") or pb.name.startswith("shoulder") or "hose" in (pa.name, pb.name)):
                        continue
                    x = swung(body, pose, pa, outfit) if pa.name == "hose" else pa
                    y = swung(body, pose, pb, outfit) if pb.name == "hose" else pb
                    ma = matrix(body, pose, one, a, pa.name, outfit, pack)
                    mb = matrix(body, pose, two, b, pb.name, outfit, pack, leant)
                    into = np.linalg.solve(mb, ma)
                    c = move(into, x.corners)
                    low, high = c.min(0), c.max(0)
                    if (low > y.high).any() or (high < y.low).any():
                        continue
                    key = (pa, pb, np.round(into / 0.004).astype(int).tobytes(),
                           (body, pose, outfit) if "hose" in (pa.name, pb.name) else None)
                    if key not in cache:
                        cache[key] = inside(x, y, into, low, high)
                    deep = cache[key]
                    if not deep:
                        continue
                    name = (a, b, one, two, pa.name, pb.name)
                    worst = found.get(name)
                    if worst and worst[0] >= deep[0][0]:
                        continue
                    for far, _, spot in deep[:12]:
                        if worst and worst[0] >= far:
                            break
                        if b == "pack" and pb.name == "chest" and plugged(a, b, spot):
                            continue
                        world = move(mb, np.array([spot]))[0]
                        if (body, pose) not in cloth:
                            p, f = bend(body, pose)
                            cloth[body, pose] = BVHTree.FromPolygons(p.tolist(), f.tolist())
                        trees = [BVHTree.FromPolygons(move(m, s.v).tolist(), s.f.tolist()) for m, s in ((ma, x), (mb, y))]
                        if seen(Vector(world.tolist()), trees + [cloth[body, pose]]):
                            found[name] = (far, body, pose, outfit, [round(float(v), 2) for v in world])
                            break
    return [(*k, *v) for k, v in found.items()]


def covered(job):
    """Where cloth comes through one set's plates as the body bends: share of the part's outer face, and how deep."""
    set_name, slot = job
    out = []
    for body in POSES["people"]:
        before = {}
        for pose in sorted(POSES["people"][body]["poses"], key=lambda p: p != "stand"):
            p, f = bend(body, pose, ("suit_pressure", "gloves") if slot != "helmet" else ("skin_head",),
                        set_name if slot == "pack" else None)
            cloth = BVHTree.FromPolygons(p.tolist(), f.tolist())
            for part in PIECES[set_name, slot]:
                if part.name == "hose":
                    continue
                m = matrix(body, pose, set_name, slot, part.name, f"h:{set_name}" if slot == "arms" else "")
                v = move(m, part.v)
                n = part.n @ np.linalg.inv(m[:3, :3])
                n /= np.linalg.norm(n, axis=1)[:, None]
                count, deep, where = 0, 0.0, None
                for i, (q, face) in enumerate(zip(v.tolist(), n)):
                    near, normal, _, _ = cloth.find_nearest(Vector(q), 0.04)
                    if near is None:
                        continue
                    d = (near - Vector(q)).dot(normal)
                    if d > CLOTH and normal.dot(Vector(face)) > 0.5:
                        count += 1
                        if d > deep:
                            deep, where = d, q
                share = count / len(v)
                if pose == "stand":
                    before[part.name] = share
                    continue
                more = share - before.get(part.name, 0.0)
                if more > 0.03:
                    out.append((set_name, slot, part.name, body, pose, more, deep, [round(float(x), 2) for x in where]))
    return out


def check(poses, workers=None, slots=NEAR):
    load(poses)
    hose_ends()
    jobs = [(a, b, s) for a, b in slots for s in SETS]
    with Pool(workers or min(4, os.cpu_count())) as pool:
        return [row for rows in pool.imap_unordered(pairs, jobs) for row in rows]


def through(poses, workers=None):
    load(poses)
    with Pool(workers or min(4, os.cpu_count())) as pool:
        return [row for rows in pool.imap_unordered(covered, itertools.product(SETS, SLOTS)) for row in rows]


def say(bad, rows=8):
    for a, b in NEAR:
        mine = sorted((x for x in bad if x[:2] == (a, b)), key=lambda x: -x[6])
        mixes = {x[2:4] for x in mine}
        print(f"{a} and {b}: {len(mixes)} mixes show a fault")
        groups = {}
        for x in mine:
            groups.setdefault((x[4], x[5]), []).append(x)
        for (pa, pb), xs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            print(f"    {pa} into {pb}: {len(xs)} mixes")
            for x in xs[:rows]:
                print(f"        {x[2]:18} {x[3]:18} {x[6] * 1000:3.0f} mm  {x[7]} {x[8]} with {x[9]} at {x[10]}")


def worst(bad):
    """Millimetres of the deepest fault of each mix."""
    out = {}
    for x in bad:
        key = " ".join(x[:4])
        out[key] = max(out.get(key, 0), round(x[6] * 1000))
    return out


def news(bad, mode):
    """The mixes that are worse than posed_known.json says."""
    known = json.loads(KNOWN.read_text())[mode] if KNOWN.exists() else {}
    return {k: v for k, v in worst(bad).items() if v > known.get(k, 0) + GREW * 1000}


def dump(short, to):
    godot = os.environ.get("GODOT") or next(iter(sorted((ROOT / "build" / "godot").glob("Godot*[!p]"))), "godot")
    subprocess.run([str(godot), "--headless", "--path", str(ROOT / "client"), "-s", "res://gear/dev/posed.gd", "--", str(to)]
                   + (["short"] if short else []), check=True, stdout=subprocess.DEVNULL)


def read(path):
    data = Path(path).read_bytes()
    return json.loads(gzip.decompress(data) if str(path).endswith(".gz") else data)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--short", action="store_true")
    args.add_argument("--keep", action="store_true")
    args.add_argument("--poses")
    args.add_argument("--cloth", action="store_true", help="list cloth through plates instead")
    args.add_argument("--accept", action="store_true")
    args.add_argument("--out", help="write what was found, as JSON")
    a = args.parse_args()
    if a.keep:
        dump(True, "/tmp/posed_short.json")
        with open(SHORT, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as z:
            z.write(Path("/tmp/posed_short.json").read_bytes())
        return
    path = a.poses or (SHORT if a.short else "/tmp/posed.json")
    if not a.poses and not a.short:
        dump(False, path)
    fail = []
    if a.cloth:
        bad = through(read(path))
        for r in sorted(bad, key=lambda r: -r[5])[:80]:
            print(f"{r[0]:18} {r[1]:7} {r[2]:12} {r[3]:8} {r[4]:8} {r[5]:.3f} {r[6] * 1000:3.0f} mm at {r[7]}")
        print(f"{len(bad)} found")
    else:
        bad = check(read(path))
        say(bad)
        mode = "short" if a.short else "full"
        if a.accept:
            known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {}
            known[mode] = worst(bad)
            KNOWN.write_text(json.dumps(known, indent=0, sort_keys=True) + "\n")
        fail = news(bad, mode)
        for key, mm in sorted(fail.items()):
            print(f"NEW: {key}, {mm} mm")
        print(f"{len(worst(bad))} mixes show a fault, {len(fail)} of them new")
    if a.out:
        Path(a.out).write_text(json.dumps(bad))
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
