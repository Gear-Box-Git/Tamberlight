"""What stands in the way of the tram and the taxis: both against everything that is drawn, solid or not.

    python -m art.places.vantry.clearance"""
import json
import math

import numpy as np

from ..kit.place import OUT
from ..overlaps import _load
from ..kits.canyon import CAB, CAB_LONG, SUNK
from .canyon import CAR, car_at

ROOM, STEP = 0.3, 0.35  # metres left free all round a car; seconds between two looks, in which one goes 3 m at most


def _points(parts):
    """Points on every face, 1.2 m apart or less."""
    out = []
    for _, p, tri, _ in parts:
        c = p[tri]
        if not len(c):
            continue
        n = np.maximum(1, 2 ** np.ceil(np.log2(np.maximum(np.linalg.norm(c - np.roll(c, 1, 1), axis=2).max(1) / 1.2, 1)))).astype(int)
        for k in np.unique(n):
            q = c[n == k]
            g = np.array([(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)])
            out.append((q[:, None, 0] + (q[:, 1] - q[:, 0])[:, None] * g[None, :, :1] + (q[:, 2] - q[:, 0])[:, None] * g[None, :, 1:]).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def in_the_way():
    """[(piece, where it stands, where the car is)]"""
    line = json.load(open(f"{OUT}/vantry_tram.json"))
    seen = [car_at(line, t) for t in np.arange(0, line["lap_seconds"], STEP)]
    cars = np.unique(np.round([[*p, y] for p, y in seen], 2), axis=0)
    long, high, wide = CAR["room"]  # half the length, the height and half the width
    # cars leave a hand's width at their platforms
    return _look(cars, long, wide, CAR["floor"], -0.2, lambda node: "tram" in node, ("cy_tram", "cy_taxi_stand")) + \
        _look(cars, long + CAR["wall"] * 2, wide + CAR["wall"] * 2, CAR["floor"], -0.2, lambda node: True, (), only=("cy_taxi_stand",), room=0.04)


def in_the_way_of_taxis():
    """The same for the cabs, whose ways must also keep clear of the trams that hang under the cables."""
    line, air = (json.load(open(f"{OUT}/{n}.json")) for n in ("vantry_tram", "vantry_taxi"))
    step = air["step"]
    at = []
    for way in air["ways"]:
        path = np.array(way["path"])
        t = np.arange(0, (len(path) - 1) * step, 0.12)
        at.append(np.stack([np.interp(t, np.arange(len(path)) * step, path[:, k]) for k in range(4)], axis=1))
    cabs = np.unique(np.round(np.concatenate(at), 2), axis=0)
    wide, high = CAB["room"][2] + 2 * CAB["wall"], CAB["room"][1] + 0.45
    found = _look(cabs, CAB_LONG, wide, -SUNK, high, lambda node: False, ("cy_taxi",), ground=True)
    hung = np.concatenate([np.array(g["path"]) for g in line["legs"]])
    for x, y, z, yaw in cabs:
        r = hung - (x, y, z)
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        along, across = r[:, 0] * c - r[:, 2] * s, r[:, 0] * s + r[:, 2] * c
        # a tram is as wide as 1.25 m to each side of its cable and hangs from it
        near = (r[:, 1] + 1 > -SUNK) & (r[:, 1] + CAR["floor"] - 0.3 < high) & (np.abs(along) < CAB_LONG + 1.25) & (np.abs(across) < wide + 1.25)
        if near.any():
            found.append(("a tram", [], (round(x), round(y), round(z))))
    return found


def _look(cars, long, wide, floor, top, own, kin, ground=False, only=(), room=ROOM):
    d = json.load(open(f"{OUT}/vantry.json"))
    low, far = floor - (0 if ground else room), math.hypot(long, wide) + room
    found = []

    def look(name, at, w):
        w = w[((w > cars[:, :3].min(0) - 9) & (w < cars[:, :3].max(0) + 9)).all(1)]
        for x, y, z, yaw in cars:
            r = w - (x, y, z)
            r = r[(np.abs(r[:, 0]) < far) & (np.abs(r[:, 2]) < far) & (r[:, 1] > low) & (r[:, 1] < top)]
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            if (len(r) and ((np.abs(r[:, 0] * c - r[:, 2] * s) < long + room) & (np.abs(r[:, 0] * s + r[:, 2] * c) < wide + room)).any()):
                found.append((name, np.round(at).tolist(), (round(x), round(y), round(z))))
                return

    hidden = lambda group: group.startswith("standin")
    if d["own"]:
        for node, parts in _load("vantry").items():
            if not own(node) and not hidden(d["groups"].get(node, "")):
                look(node, np.zeros(3), _points(parts))
    kits, points = {}, {}
    for s in d["instances"]:
        name = s["piece"]
        if hidden(s["group"]) or name.startswith(kin) or only and name not in only:
            continue
        kit = kits.setdefault(s["kit"], None) or _load(s["kit"])
        kits[s["kit"]] = kit
        reach = np.linalg.norm(np.concatenate([p for _, p, _, _ in kit[name]]), axis=1).max()
        for f in np.array(s["xf"], float):
            m, at = f[:9].reshape(3, 3).T, f[9:12]
            if np.linalg.norm(cars[:, :3] - at, axis=1).min() > reach * np.linalg.norm(m, axis=0).max() + 9:
                continue
            if name not in points:
                points[name] = _points(kit[name])
            look(name, at, points[name] @ m.T + at)
    return found


if __name__ == "__main__":
    for row in in_the_way() + in_the_way_of_taxis():
        print(*row)
