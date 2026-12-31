"""Measures the game's people in their pressure suit, so armour is built to fit them.

    python art/gear/measure.py

Writes art/gear/body.json and art/gear/body_shell.npz (the skins armour is laid on, from body_m) and client/gear/body_fit.gd (how each
part of the body differs on the others). Run again if the people or their suit change.
CHARACTERS can point at another copy of client/assets/character.
"""
import json
import math
import os
import struct
from pathlib import Path

import bpy  # noqa: F401  first: it provides mathutils
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PEOPLE = Path(os.environ.get("CHARACTERS", ROOT / "client" / "assets" / "character"))
BODIES = ("body_m", "body_f", "body_m2", "body_f2")
BONE = {"hips": "pelvis", "spine": "spine_01", "chest": "spine_03", "head": "head", "upper_arm": "upperarm_r", "forearm": "lowerarm_r",
        "hand": "hand_r", "thigh": "thigh_r", "shin": "calf_r", "foot": "foot_r"}
NEXT = {"upper_arm": "forearm", "forearm": "hand", "thigh": "shin", "shin": "foot"}
# Armour is built with the arms hanging, because that is how pieces meet when someone stands.
HANG = {"upper_arm": (0.258, 0.018, -0.966), "forearm": (0.196, 0.137, -0.971)}
TRUNK = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_r", "clavicle_l", "neck_01")
AROUND = 36
# The trunk leans forward of the origin. Armour is built with it centred, and moved back when worn.
LEAN = 0.028
# Height of the belt line and half its width.
BELT = (1.0, 0.045)
HEIGHTS = [0.78 + 0.02 * i for i in range(40)]
ALONG = [-0.3 + 0.05 * i for i in range(32)]


def person(name):
    """Joints and the pressure suit's triangles, in build axes (x right, y forward, z up)."""
    data = (PEOPLE / f"suit_dray_{name}.glb").read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        kind = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        assert not v.get("byteStride")
        return np.frombuffer(blob, kind, a["count"] * wide, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, wide)

    joints = {}
    stack = [(n, np.zeros(3)) for n in doc["scenes"][0]["nodes"]]
    suit = None
    while stack:
        i, at = stack.pop()
        node = doc["nodes"][i]
        at = at + np.array(node.get("translation", (0, 0, 0)))
        joints[node["name"]] = Vector((at[0], -at[2], at[1]))
        stack += [(c, at) for c in node.get("children", ())]
        if node["name"] == "suit_pressure":
            suit = node
    names = [doc["nodes"][n]["name"] for n in doc["skins"][suit["skin"]]["joints"]]
    part = doc["meshes"][suit["mesh"]]["primitives"][0]
    p = read(part["attributes"]["POSITION"]).astype(float)
    p = np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
    f = read(part["indices"]).reshape(-1, 3).astype(int)
    owner = read(part["attributes"]["JOINTS_0"])[np.arange(len(p)), read(part["attributes"]["WEIGHTS_0"]).argmax(1)]
    return joints, p, f, np.array(names)[owner]


def radii(tree, middles, front, out):
    grid = np.full((len(middles), AROUND), np.nan)
    for j, c in enumerate(middles):
        for i in range(AROUND):
            q = math.tau * i / AROUND
            d = front * math.cos(q) + out * math.sin(q)
            hit, normal, _, far = tree.ray_cast(c + d * 0.4, -d, 0.4)
            if hit:
                grid[j, i] = 0.4 - far
    return grid


def fill(grid, blur=1):
    """Close the holes where limbs were left out, ride over folds, then smooth."""
    rows, wide = grid.shape
    for j in range(rows):
        good = np.flatnonzero(~np.isnan(grid[j]))
        if len(good) >= wide // 4:
            grid[j] = np.interp(np.arange(wide), np.concatenate([good - wide, good, good + wide]), np.tile(grid[j][good], 3))
    whole = np.flatnonzero(~np.isnan(grid).any(1))
    for j in range(rows):
        grid[j] = grid[whole[np.abs(whole - j).argmin()]]
    pad = np.pad(grid, ((1, 1), (0, 0)), "edge")
    top = np.max([np.roll(pad, s, 1)[1 + k:rows + 1 + k] for s in (-1, 0, 1) for k in (-1, 0, 1)], 0)
    grid = (grid + top) / 2
    for _ in range(blur):
        pad = np.pad(grid, ((1, 1), (0, 0)), "edge")
        grid = pad[1:-1] * 0.5 + (pad[:-2] + pad[2:]) * 0.25
        grid = grid * 0.5 + (np.roll(grid, 1, 1) + np.roll(grid, -1, 1)) * 0.25
    return grid


def tight(r):
    """A string pulled round a cross section."""
    q = np.arange(len(r)) * math.tau / len(r)
    x, y = np.sin(q) * r, np.cos(q) * r
    out = r.copy()
    n = len(r)
    for i in range(n):
        for a in range(1, n // 2):
            for b in range(1, n // 2 - a + 1):
                j, k = (i - a) % n, (i + b) % n
                # Where the line from j to k crosses the ray at i.
                dx, dy = x[k] - x[j], y[k] - y[j]
                under = math.sin(q[i]) * dy - math.cos(q[i]) * dx
                if abs(under) > 1e-9:
                    out[i] = max(out[i], (x[j] * dy - y[j] * dx) / under)
    return out


def frame(name, axis):
    """Front and outward directions of a limb, the same way worn.py works them out."""
    front = (Vector((0, 1, 0)) - axis * axis.y).normalized()
    out = Vector((1, 0, 0))
    return front, (out - axis * out.dot(axis) - front * out.dot(front)).normalized()


def measure(name):
    joints, p, f, owner = person(name)
    at = {k: joints[b] for k, b in BONE.items()}

    def tree(bones):
        keep = np.isin(owner, bones)
        return BVHTree.FromPolygons(p.tolist(), f[keep[f].all(1)].tolist())

    trunk = tree(TRUNK)
    middles = []
    for z in HEIGHTS:
        ends = [trunk.ray_cast(Vector((0, d * 0.5, z)), Vector((0, -d, 0)))[0] for d in (1, -1)]
        middles.append((ends[0].y + ends[1].y) / 2 if all(ends) else np.nan)
    middles = np.array(middles)
    good = ~np.isnan(middles)
    middles = np.interp(HEIGHTS, np.array(HEIGHTS)[good], middles[good])
    for _ in range(3):
        middles = np.convolve(np.pad(middles, 1, "edge"), (0.25, 0.5, 0.25), "valid")
    grid = fill(radii(trunk, [Vector((0, y, z)) for y, z in zip(middles, HEIGHTS)], Vector((0, 1, 0)), Vector((1, 0, 0))), 2)
    grid = (grid + np.roll(grid[:, ::-1], 1, 1)) / 2  # both sides alike
    # Belts are pulled tight over the hip pockets instead of cutting through them.
    raw = radii(trunk, [Vector((0, y, z)) for y, z in zip(middles, HEIGHTS)], Vector((0, 1, 0)), Vector((1, 0, 0)))
    for j, z in enumerate(HEIGHTS):
        share = min(1.0, max(0.0, 1.0 - (abs(z - BELT[0]) - BELT[1]) / 0.04))
        if share > 0:
            r = np.nan_to_num(raw[j - 1:j + 2]).max(0)  # gaps count as nothing: the string crosses them
            r = np.maximum(r, np.roll(r[::-1], 1))
            grid[j] += share * np.maximum(0, tight(r) + 0.001 - grid[j])
    out = {"joints": {}, "torso": {"middle": middles, "radius": grid}, "limbs": {}, "raw": {}}
    for part, following in NEXT.items():
        bone = at[following] - at[part]
        axis = bone.normalized()
        if part in HANG:
            hang = Vector(HANG[part]).normalized()
            turn = hang.rotation_difference(axis)
            front, side = (turn @ v for v in frame(part, hang))
        else:
            front, side = frame(part, axis)
        chain = {"upper_arm": ("upperarm_r", "lowerarm_r"), "forearm": ("upperarm_r", "lowerarm_r", "hand_r"), "thigh": ("thigh_r", "calf_r"), "shin": ("thigh_r", "calf_r", "foot_r")}[part]
        raw = radii(tree(chain), [at[part] + bone * t for t in ALONG], front, side)
        out["raw"][part] = np.nan_to_num(raw)
        out["limbs"][part] = fill(raw)
    # Joints with the arms hanging.
    stand = dict(at)
    for part in ("upper_arm", "forearm"):
        stand[NEXT[part]] = stand[part] + Vector(HANG[part]).normalized() * (at[NEXT[part]] - at[part]).length
    out["joints"] = stand
    out["rest"] = joints
    rows = [int(np.abs(np.array(HEIGHTS) - (at["hips"].z + (at["upper_arm"].z - at["hips"].z) * s)).argmin()) for s in (0.55, 0.65, 0.75)]
    out["back"] = float(np.mean([middles[r] - grid[r, 18] for r in rows]))
    palm = json.loads((PEOPLE / "people.json").read_text())[name]["palm_normal_r"]
    down = (joints["middle_01_r"] - joints["hand_r"])
    out["hand"] = (down.length, down.normalized(), -Vector((palm[0], -palm[2], palm[1])).normalized())
    return out


def main():
    people = {b: measure(b) for b in BODIES}
    m = people["body_m"]
    # Straps go right round, so they are laid over the fullest of the four people at each point, once each
    # person's own stretch is taken off.
    span = slice(6, 25)
    straps = {part: np.max([b["raw"][part] * m["limbs"][part][span].mean() / b["limbs"][part][span].mean() for b in people.values()], 0) for part in NEXT}
    tidy = lambda a: [[round(float(v), 4) for v in row] for row in a]  # noqa: E731
    (HERE / "body.json").write_text(json.dumps({
        "joints": {k: [round(v.x, 4), round(v.y - LEAN, 4), round(v.z, 4)] for k, v in m["joints"].items()}, "heights": [round(h, 3) for h in HEIGHTS], "along": [round(t, 3) for t in ALONG],
        "torso": {"middle": [round(float(v) - LEAN, 4) for v in m["torso"]["middle"]], "radius": tidy(m["torso"]["radius"])},
        "limbs": {k: tidy(v) for k, v in m["limbs"].items()}, "straps": {k: tidy(v) for k, v in straps.items()}}))
    _, p, f, _ = person("body_m")
    np.savez_compressed(HERE / "body_shell.npz", p=(p - (0, LEAN, 0)).astype(np.float32), f=f.astype(np.uint16))
    fit = {}
    for name, b in people.items():
        one = {}
        for part, following in NEXT.items():
            j, k = b["joints"], m["joints"]
            along = (j[following] - j[part]).length / (k[following] - k[part]).length
            span = slice(6, 25)
            one[part] = [round(float(b["limbs"][part][span].mean() / m["limbs"][part][span].mean()), 3), round(along, 3)]
        # The trunk: width, height and depth between hips and shoulders, compared at the same share of the way up.
        low, high = b["joints"]["hips"].z, b["joints"]["upper_arm"].z
        l0, h0 = m["joints"]["hips"].z, m["joints"]["upper_arm"].z
        for part, (s0, s1) in {"hips": (-0.05, 0.2), "spine": (0.15, 0.5), "chest": (0.5, 0.95)}.items():
            def size(q, lo, hi):
                rows = [int(np.abs(np.array(HEIGHTS) - (lo + (hi - lo) * s)).argmin()) for s in np.linspace(s0, s1, 6)]
                g = q["torso"]["radius"][rows]
                return g[:, 9].mean(), g[:, 0].mean() + g[:, 18].mean(), np.mean([q["torso"]["middle"][r] + (g[i, 0] - g[i, 18]) / 2 for i, r in enumerate(rows)])
            w, d, y = size(b, low, high)
            w0, d0, y0 = size(m, l0, h0)
            j, k = b["joints"][part], m["joints"][part]
            up = (high - low) / (h0 - l0)
            # Shift: where the part's middle sits from its bone here, against where scaling alone would put it.
            rise = (low + (k.z - l0) * up) - j.z
            one[part] = [round(float(w / w0), 3), round(float(up), 3), round(float(d / d0), 3), round(float((y - j.y) - (y0 - k.y) * d / d0), 4), round(float(rise), 4)]
        # Things that keep their size: collars sit at the neck, packs against the back below the shoulders.
        chest, neck, neck0 = m["joints"]["chest"], b["rest"]["neck_01"], m["rest"]["neck_01"]
        one["neck"] = game(chest + neck - neck0)
        one["back"] = game(Vector((0, chest.y + b["back"] - m["back"], chest.z + high - h0)))
        size, down, out = b["hand"]
        one["hand"] = [round(size / m["hand"][0], 3)] + game(down) + game(out)
        one["foot"] = round((b["rest"]["ball_r"] - b["rest"]["foot_r"]).length / (m["rest"]["ball_r"] - m["rest"]["foot_r"]).length, 3)
        fit[name] = one
    lines = ["## How armour is stretched and placed on each of the game's people. Made by art/gear/measure.py; do not edit.", "class_name BodyFit", "",
             "## Joints of the person armour is built on, with the arms hanging. Right side.", "const JOINTS := {"]
    for k, v in m["joints"].items():
        lines.append('\t"%s": Vector3(%.4f, %.4f, %.4f),' % (k, v.x, v.z, LEAN - v.y))
    lines += ["}", "## limbs: thickness, length. trunk: width, height, depth, then metres to move forward and up.",
              "## neck and back: where collars and packs sit. hand: size, then the way it points and the way its back faces.", "const PEOPLE := {"]
    for name, one in fit.items():
        lines.append('\t"%s": {' % name)
        lines += ['\t\t"%s": %s,' % kv for kv in one.items()]
        lines.append("\t},")
    (ROOT / "client" / "gear" / "body_fit.gd").write_text("\n".join(lines + ["}", ""]))


def game(v):
    return [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]


if __name__ == "__main__":
    main()
