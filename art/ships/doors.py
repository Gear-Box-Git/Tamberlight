#!/usr/bin/env python3
"""Look at a ship's outer doors as a person would: python art/ships/doors.py tern

Finds steps too steep to climb, treads that do not lie level, parts that poke out through a shut door,
and things left hanging in an open doorway.
"""
import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check                                                                                    # noqa: E402
from solids import area, posed, samples                                                         # noqa: E402

STEEP = 45                               # degrees; people stop at 46
CELL = .04


def drop(tri, p):
    """First surface under each point: (height, up part of its normal, normal), nan where there is none."""
    n, _ = area(tri)
    out = np.full((len(p), 4), np.nan)
    A, B, C = tri[:, 0], tri[:, 1], tri[:, 2]
    den = (B[:, 2]-C[:, 2])*(A[:, 0]-C[:, 0])+(C[:, 0]-B[:, 0])*(A[:, 2]-C[:, 2])
    ok = np.abs(den) > 1e-10
    A, B, C, den, n = A[ok], B[ok], C[ok], den[ok], n[ok]
    for i, q in enumerate(p):
        u = ((B[:, 2]-C[:, 2])*(q[0]-C[:, 0])+(C[:, 0]-B[:, 0])*(q[2]-C[:, 2]))/den
        v = ((C[:, 2]-A[:, 2])*(q[0]-C[:, 0])+(A[:, 0]-C[:, 0])*(q[2]-C[:, 2]))/den
        k = np.flatnonzero((u > -1e-6) & (v > -1e-6) & (u+v < 1+1e-6))
        y = u[k]*A[k, 1]+v[k]*B[k, 1]+(1-u[k]-v[k])*C[k, 1]
        y[y > q[1]] = -np.inf
        if len(k) and y.max() > -np.inf:
            j = k[int(np.argmax(y))]
            out[i] = y.max(), *n[j]
    return out


def steps(d, g, shown):
    """Faults of the way down from door group g. shown: every triangle with that door open."""
    bad = []
    ramps = [s for s in d["solids"] if s["door"] == g and s["when"] == "open" and s["kind"] in ("ramp", "stair")]
    for s in ramps:
        R, h = check.rotmat(s["quat"]), np.array(s["half"])
        k = int(np.argmax(np.abs(R[1])))
        up = R[:, k]*np.sign(R[1, k])
        lean = np.degrees(np.arccos(min(1, up[1])))
        if lean > STEEP and max(h) > .4:
            bad.append(f"{g}: the way in slopes {lean:.0f} degrees, people climb {STEEP}")
        if lean < 3 or max(h) < .8:
            continue
        flat = [m for m in range(3) if m != k]
        a = max(flat, key=lambda m: abs(R[1, m]))                   # down the slope
        b = next(m for m in flat if m != a)
        top = np.array(s["pos"])+up*h[k]
        p = np.array([top+R[:, a]*u+R[:, b]*v for u in np.linspace(-h[a]*.95, h[a]*.95, max(8, int(h[a]/.03))) for v in (-.2, 0, .2)])
        near = shown[np.all((shown.max(1) > p.min(0)-.5) & (shown.min(1) < p.max(0)+.5), 1)]
        hit = drop(near, p+[0, .35, 0])
        ok = np.abs(hit[:, 0]-p[:, 1]) < .35
        good = ok & ((np.abs(hit[:, 2]) > .98) | (np.abs(hit[:, 1:]@up) > .98))
        if good.mean() < .6:
            bad.append(f"{g}: only {good.mean():.0%} of the way in has a tread that lies level")
    return bad


def close_by(t, lo, hi, long=1.0):
    """The triangles that reach into a box, with long ones cut in four until only the parts of them near it are left.
    On a big hull one triangle can be 100 m long, and points all over it would fill the memory."""
    done = []
    while len(t):
        t = t[np.all((t.max(1) > lo) & (t.min(1) < hi), 1)]
        big = np.ptp(t, 1).max(1) > long
        done.append(t[~big])
        a, b, c = t[big].transpose(1, 0, 2)
        ab, bc, ca = (a+b)/2, (b+c)/2, (c+a)/2
        t = np.stack([a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca], 1).reshape(-1, 3, 3)
    return np.concatenate(done) if done else t


def poking(d, g, out):
    """Parts of a shut outer door, other than its skin, that a person facing it from outside can see."""
    door = next(x for x in d["doors"] if x["group"] == g)
    pos = np.array(door["pos"], float)+[0, door["size"][1]/2, 0]
    mine = {m["part"] for m in d["motions"] if m["group"] == g} & set(out)
    if not mine:
        return []
    reach = max(2.0, *door["size"])
    fine = max(CELL, reach/125)                                      # a hangar door of 30 m needs no 4 cm grid
    skin = max(mine, key=lambda k: area(out[k])[1].sum())
    n, a = area(out[skin])
    way = np.eye(3)[int(np.argmax((np.abs(n)*a[:, None]).sum(0)))]    # square to the door, and away from the rooms
    mid = np.mean([(np.array(r["min"])+r["max"])/2 for r in d["rooms"] if r["name"] in door["joins"]], 0)
    way = way*(1 if (out[skin].reshape(-1, 3).mean(0)-mid)@way > 0 else -1)
    side = [i for i in range(3) if not way[i]]
    pts = {}
    for k, t in out.items():
        t = t[np.all((t.max(1) > pos-reach) & (t.min(1) < pos+reach), 1)]
        if len(t):
            t = close_by(t, pos-2*reach, pos+2*reach)
            pts[k] = samples(t, fine*.6)
    p = np.concatenate(list(pts.values()))
    who = np.concatenate([np.full(len(q), i) for i, q in enumerate(pts.values())])
    cell = np.floor((p[:, side]-pos[side]+2*reach)/fine).astype(int)
    wide = int(4*reach/fine)+2
    ok = np.all((cell >= 0) & (cell < wide), 1)
    p, who, cell = p[ok], who[ok], cell[ok]
    key, high = cell[:, 0]*wide+cell[:, 1], p@way
    bad = []
    for i, k in enumerate(pts):
        if k not in mine:
            continue
        me = who == i
        top = np.full(wide*wide, -np.inf)
        np.maximum.at(top, key[~me], high[~me])
        vis = high[me] > top[key[me]]+.004
        m2 = len(np.unique(key[me][vis]))*fine**2
        part = m2/max(1e-9, len(np.unique(key[me]))*fine**2)
        if m2 > .01 and k != skin and part < .5:
            at = np.round(p[me][vis].mean(0), 2).tolist()
            bad.append(f"{g}: {k} pokes out of the shut door near {at}, {part:.0%} of it")
    return bad


def left_behind(d, g, shown, mine=None):
    """What stays hanging across a doorway when its door has gone, such as lettering that belongs on the door."""
    mine = {m["part"] for m in d["motions"] if m["group"] == g} if mine is None else mine
    bad = []
    for s in d["solids"]:
        h = np.array(s["half"], float)
        k = int(np.argmin(h))
        if s["door"] != g or s["when"] != "shut" or s["kind"] != "wall" or k == 1:
            continue
        h = h-.08
        h[k] = .15
        for name, t in shown.items():
            if name in mine:
                continue
            t = t[np.all(np.abs((t-np.array(s["pos"]))@check.rotmat(s["quat"])) < h, (1, 2))]
            m2 = area(t)[1].sum() if len(t) else 0
            if m2 > .001*max(1, 4*np.prod(np.delete(h, k))):
                bad.append(f"{g}: {m2*1e4:.0f} cm2 of {name} hangs in the open doorway near {np.round(t.mean((0, 1)), 2).tolist()}")
    return bad


def faults(folder):
    folder = os.path.abspath(folder)
    d = json.load(open(os.path.join(folder, os.path.basename(folder)+".json")))
    bad = []
    around = {}
    for x in d["doors"]:
        if "outside" in x["joins"]:                    # the doorway, and its way down
            p = np.array([np.array(x["pos"])-3-max(x["size"]), np.array(x["pos"])+3+max(x["size"])]
                         + [np.array(s["pos"])+k*(np.linalg.norm(s["half"])+1) for s in d["solids"] if s["door"] == x["group"] for k in (-1, 1)])
            around.setdefault(x["group"], []).append((p.min(0), p.max(0)))
    shut = posed(folder, "out_lod0", {"gear": 1}, sum(around.values(), []))
    for g in sorted(around):
        out, ins = (posed(folder, stem, {"gear": 1, g: 1}, around[g]) for stem in ("out_lod0", "in"))
        bad += steps(d, g, np.concatenate([*out.values(), *ins.values()]))
        bad += left_behind(d, g, out)+left_behind(d, g, ins)
        bad += poking(d, g, shut)
    for k in d.get("docks", []):                       # docked, the door and its steps must be out of the way too
        for stem in ("out_lod0", "in"):
            shown = posed(folder, stem, {"gear": 0, k["group"]: 1}, around[k["door"]])
            bad += [f"docked, {b}" for b in left_behind(d, k["door"], shown, ())]
    return bad


if __name__ == "__main__":
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "client", "assets", "ships")
    for ship in sys.argv[1:]:
        print(ship, faults(os.path.join(here, ship)) or "ok")
