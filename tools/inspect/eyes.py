#!/usr/bin/env python3
"""Where to stand to see each outside moving part of a ship move, for look_round.gd. Needs numpy and embreex.

    python3 tools/inspect/eyes.py tern > /tmp/tern.cams
    … look_round.gd -- subject=ship:tern out=/tmp/tern cam=file:/tmp/tern.cams stage=space torch=5
    python3 tools/inspect/sheet.py /tmp/tern --columns 4 --rows 2 --wide 480

From 60 directions it counts how much of the part shows while it moves, and takes the best one and the best of those well away from it.
A group of five or more, such as rows of heat panels, gets one side each. Seven pictures from each: 0, 10, 25, 50, 75, 90 and 100 % of the way, or from one end over the middle to the other for flaps and rudders.
"""
import re
import sys

import numpy as np

import holes
import space
import swing

STEPS = (0, .1, .25, .5, .75, .9, 1)
FOV = 60.0
HANDS = re.compile("stick|lever|switch|throttle|pedal|fuse|yoke|knob|valve")       # worked from a seat


def eyes(s, bodies):
    still, out, whole = {}, [], float(np.linalg.norm(s.hi.max(0) - s.lo.min(0)))
    groups = {}
    for b in bodies:
        if b.name.startswith("out:"):
            groups.setdefault(b.group, []).append(b)
    W = holes.around(60)
    for group, team in groups.items():
        T = swing.Team(s, team)
        still = holes.Still(s, T.moved)
        low = -1 if swing.BOTH.match(group) else 0
        bunches = holes.bunches(s, team)
        for n, (lo, hi, own) in enumerate(bunches):
            shut, lo, hi = (lo, hi), lo.copy(), hi.copy()
            for v in (low, .5, 1):
                for b in own:
                    R, p = b.pose(v)
                    q = np.concatenate([s.points(i) for i in b.own]) @ R.T + p
                    lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
            mid, r = (lo + hi) / 2, max(np.linalg.norm(hi - lo) / 2, .25)
            off = r * 1.15 / np.tan(np.radians(FOV / 2))
            mine = np.zeros(s.count + 1, bool)
            for b in own:
                mine[b.own] = True
            u = np.linspace(-r, r, 26)
            score = []
            for w in W:                                                        # w looks in from outside
                eye = mid - w * off
                x = np.cross(w, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(w, x)
                g = (u[:, None, None] * x + u[None, :, None] * y).reshape(-1, 3) + mid
                d = g - eye; d /= np.linalg.norm(d, axis=1)[:, None]
                o, sees = np.broadcast_to(eye, d.shape), []
                for v in (low, .5, 1):
                    t, who, _ = holes.look(s, T, still, v, o, d, whole * 2, np.zeros(s.count, bool))
                    sees.append(mine[who])
                at = o + d * t[:, None]                                        # and into the opening it leaves
                into = (who >= 0) & ~mine[who] & (at > shut[0] - .05).all(1) & (at < shut[1] + .05).all(1)
                # what changes between poses tells more than a big plate that hardly turns
                if (still.cast(np.broadcast_to(eye, (26, 3)), holes.around(), whole)[0] < 0).mean() < .35:
                    score.append(0.0)                                          # inside the hull: nobody stands there
                    continue
                score.append(sum(q.mean() for q in sees) + 2 * (sees[0] != sees[2]).mean() + (sees[0] != sees[1]).mean() + 2 * into.mean())
            score = np.array(score)
            a = int(score.argmax())
            b = int(np.where(W @ W[a] < .6, score, -1).argmax())
            for side, k in zip("ab", (a, b) if len(bunches) < 5 else (a,)):
                eye = mid - W[k] * off
                for i, t in enumerate(STEPS):
                    out.append(f"steps_{group}_{n}{side}_{i}@{group}:{low + (1 - low) * t:g}@" + ",".join(f"{x:.3f}" for x in (*eye, *mid, FOV)))
    return out


if __name__ == "__main__":
    ship = space.ship(sys.argv[1])
    f = ship.folder
    print(";".join(eyes(ship, swing.ship_bodies(ship, {k: swing.nodes(p) for k, p in (("out:", f / f"{f.name}_out_lod0.glb"), ("", f / f"{f.name}_in.glb")) if p.exists()}, HANDS))))
