"""Holds everything written in a place against what it is written on:

    python -m art.places.writing corrin_hall vantry

  over      letters that run past the edge of their sign, plate or board
  tight     letters that all but touch its edge
  nothing   words with nothing behind them
  covered   words with something before part of them, closer than 5 cm
  hidden    words that cannot be seen at all, such as on a box behind another
  crossing  words written over other words
  turned    words upside down, or mirrored
  tiny      capitals too small to read with your face to them
"""
import importlib
import re
import sys

import numpy as np

from .faults import scene
from .kit.mesh import ry

KINDS = ("over", "tight", "nothing", "covered", "hidden", "crossing", "turned", "tiny")
STEP = 0.0015, 0.02  # what lies this many metres, or this much of a letter's height, lower than the rest is past an edge
TINY = 0.0045    # a capital of this height is seven dots high on a 1080-line screen from half a metre
UNDER = set("gjpqyQ,;")


def shown(place):
    """The place without what nobody sees at once. Bays that are built once and used many times carry every number they can have, of which the game shows one. Keeps the last, the widest."""
    found = [(int(m[1]), n) for n in place.own if (m := re.fullmatch(r"number_(\d+)(_out)?", n))]
    for k, n in found:
        if k != max(found)[0]:
            del place.own[n]
    for n, how in place.how.items():  # what only casts a shadow is never seen
        if how.get("shadow") == "only":
            place.own.pop(n, None)
    return place


def words(place):
    """All of it in place coordinates, with the thing that carries it, each kit piece only once."""
    moves = {p["name"]: p for p in place.points if p["moves"]}
    for name, mesh in place.own.items():
        p = moves.get(name)
        r, o = (ry(p["yaw"]), np.asarray(p["origin"], float)) if p else (np.eye(3), np.zeros(3))
        for w, size, x0, x1, deep, a, q in mesh.words:
            yield name, w, size, x0, x1, deep, r @ a + o, r @ q
    for (_, piece, _), items in place.inst.items():
        for m, at, _ in items:
            for w, size, x0, x1, deep, a, q in place._find(piece)[1].words:
                yield piece, w, size, x0, x1, deep, m @ a + at, m @ q


def look(place, s=None):
    """{kind: [line, ...]}"""
    s = s or scene(shown(place), hull=True)
    out = {k: {} for k in KINDS}
    laid = []
    solid = lambda k, i: ~s.glass[k]
    for name, w, size, x0, x1, deep, at, q in words(place):
        if not w.strip():
            continue
        long = np.linalg.norm(q, axis=0)
        right, up, face = (q / long).T
        wide, tall = (x1 - x0) * long[0], size * long[1]
        mid = at + right * (x0 + x1) / 2 * long[0]
        say = lambda kind, more="": out[kind].setdefault((name, w, more), []).append(mid)
        if np.linalg.det(q) < 0:
            say("turned", "mirrored")
        elif abs(face[1]) < 0.7 and up[1] < -0.5:
            say("turned", "upside down")
        if tall < TINY:
            say("tiny", "%.1f mm" % (tall * 1000))
        low = -0.25 * tall if UNDER & set(w) else 0.0
        def under(gap):
            """How far below the letters things lie, all round them `gap` from their edge, and the same above them. Nothing is inf."""
            n = max(3, int(wide / tall) + 1)
            x = np.linspace(-wide / 2, wide / 2, n)
            e = np.array([(a, tall + gap) for a in x] + [(a, low - gap) for a in x] + [(b, c) for b in (-wide / 2 - gap, wide / 2 + gap) for c in (low, tall / 2, tall)])
            o = mid + e[:, :1] * right + e[:, 1:] * up + face * (deep * long[2] + 0.004)
            down = s.shoot(o, np.tile(-face, (len(o), 1)), 0.25, lambda k, i: np.ones(len(k), bool))[0]
            return down
        down = under(0.02 * tall)
        rest = np.median(down)
        if np.isinf(rest):
            say("nothing")
            continue
        step = max(STEP[0], STEP[1] * tall)
        off = (down > rest + step) & (down < np.inf) | np.isinf(down)
        if off.any():
            say("over", "%d of %d points round it" % (off.sum(), len(off)))
        elif (under(0.22 * tall) > rest + step).any():
            say("tight")
        a, b = np.meshgrid(np.linspace(-0.49, 0.49, max(4, int(2 * wide / tall))) * wide, np.array([0.1, 0.5, 0.9]) * tall)
        o = mid + a.reshape(-1, 1) * right + b.reshape(-1, 1) * up + face * (deep * long[2] + 0.002)
        ahead = np.isfinite(s.shoot(o, np.tile(face, (len(o), 1)), 0.05, solid, most=4)[0]).mean()
        if ahead > 0.04:
            say("covered" if ahead < 0.95 else "hidden", "%d%%" % (100 * ahead))
        laid.append((name, w, mid, right, up, face, wide, tall))
    at = np.array([q[2] for q in laid]).reshape(-1, 3)
    for i, (name, w, mid, right, up, face, wide, tall) in enumerate(laid):
        for j in np.flatnonzero(np.abs((at - mid) @ face) < 0.01):
            o = laid[j]
            if j <= i or o[5] @ face < 0.95:
                continue
            v = o[2] + o[4] * o[7] / 2 - mid - up * tall / 2
            reach = lambda d: abs(o[3] @ d) * o[6] / 2 + abs(o[4] @ d) * o[7] / 2
            if abs(v @ right) < wide / 2 + reach(right) - 0.1 * min(tall, o[7]) and abs(v @ up) < tall / 2 + reach(up) - 0.1 * min(tall, o[7]):
                out["crossing"].setdefault((name, w, "and " + o[1]), []).append(mid)
    return {k: ["%s '%s' at (%.2f, %.2f, %.2f)%s %s" % (n, w, *v[0], " x%d" % len(v) if len(v) > 1 else "", more) for (n, w, more), v in found.items()]
            for k, found in out.items()}


if __name__ == "__main__":
    bad = 0
    for n in sys.argv[1:]:
        for kind, lines in look(importlib.import_module(f"art.places.sites.{n}").build()).items():
            print(f"{n} {kind}: {len(lines)}")
            for x in lines:
                print("   ", x)
            bad += len(lines)
    sys.exit(bad > 0)
