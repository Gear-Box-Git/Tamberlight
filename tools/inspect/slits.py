#!/usr/bin/env python3
"""Thin gaps in the walls, floor and roof of a place's closed rooms, through which a player sees out.

    python3 tools/inspect/slits.py ostrell_bastion odd_lot        # or: all

Looks round from several spots in every room, a ray every tenth of a degree, and lists each gap that is less than 15 cm wide with a wall
on both sides of it. Some seconds a place. The places are in the place's own axes. Rays need the walls to be solid: a wall that is one
sheet seen from behind still counts as a wall.
"""
import json
import sys

import numpy as np

import space

WIDE = .15
TURN = np.radians(np.arange(0, 360, .1))
LIFT = np.radians([-50, -35, -22, -12, -4, 3, 10, 20, 32, 45])


def boxes(data):
    r = [p for p in data["probes"] if p["interior"]]
    c, h = np.array([p["at"] for p in r], float).reshape(-1, 3), np.array([p["size"] for p in r], float).reshape(-1, 3) / 2
    return c - h, c + h


def inside(p, lo, hi, more):
    return ((p[:, None] > lo - more) & (p[:, None] < hi + more)).all(2).any(1)


def slits(s, far=80.0):
    lo, hi = boxes(s.data)
    out = []
    for l, h in zip(lo, hi):
        n = np.maximum(1, np.minimum(4, ((h - l) / 3).astype(int)))
        eyes = [(x, y, z) for x in np.linspace(l[0], h[0], n[0] + 2)[1:-1] for z in np.linspace(l[2], h[2], n[2] + 2)[1:-1] for y in (l[1] + min(1.6, .6 * (h[1] - l[1])),)]
        for e in np.array(eyes):
            for up in LIFT:
                d = np.stack([np.cos(TURN) * np.cos(up), np.full(len(TURN), np.sin(up)), np.sin(TURN) * np.cos(up)], 1)
                hit, t = s.cast(np.tile(e, (len(d), 1)), d, far)
                p = e + d * t[:, None]
                gone = (hit < 0) | ~inside(p, lo, hi, .8)
                if gone.mean() > .5 or not gone.any():      # this spot is not in the room, or all is well
                    continue
                turn = int(np.flatnonzero(~gone)[0])
                g, q, r = np.roll(gone, -turn), np.roll(p, -turn, 0), np.roll(t, -turn)
                edge = np.flatnonzero(np.diff(g.astype(int)))
                for a, b in zip(edge[::2], edge[1::2]):
                    b = (b + 1) % len(g)
                    w = np.linalg.norm(q[a] - q[b])
                    if w < WIDE and abs(r[a] - r[b]) < .4:
                        out.append((*((q[a] + q[b]) / 2), w))
    return join(np.array(out).reshape(-1, 4))


def join(f):
    """One line for each gap: (middle, height from and to, widest, times seen)."""
    rows, left = [], np.ones(len(f), bool)
    for i in np.argsort(-f[:, 3]):
        if not left[i]:
            continue
        near = left & (np.hypot(f[:, 0] - f[i, 0], f[:, 2] - f[i, 2]) < .3)
        left &= ~near
        if near.sum() >= 2:                                   # a single ray can slip between two corners that touch
            rows.append(dict(at=f[near, :3].mean(0).round(2).tolist(), y=[round(float(v), 2) for v in (f[near, 1].min(), f[near, 1].max())], wide=round(float(np.median(f[near, 3])), 3), times=int(near.sum())))
    return sorted(rows, key=lambda r: -r["times"])


if __name__ == "__main__":
    names = sys.argv[1:] or sys.exit(__doc__)
    if names == ["all"]:
        data = {p.stem: json.loads(p.read_text()) for p in space.PLACES.glob("*.json")}
        names = sorted(n for n, d in data.items() if isinstance(d, dict) and any(q.get("interior") for q in d.get("probes", [])))
    for n in names:
        rows = slits(space.place(n))
        print(f"{n}: {len(rows)} gaps", flush=True)
        for r in rows:
            print(f"    at {r['at']}, from {r['y'][0]} to {r['y'][1]} high, {r['wide'] * 100:.1f} cm wide, seen {r['times']} times")
