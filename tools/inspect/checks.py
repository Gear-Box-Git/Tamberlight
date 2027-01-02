#!/usr/bin/env python3
"""Nine checks on how things are put together, for whole ships and places. Needs numpy and embreex.

    python3 tools/inspect/checks.py ship:tern place:vantry        these
    python3 tools/inspect/checks.py --limit                       models that changed; exits with 1 if one has more finds than known.json allows
    python3 tools/inspect/checks.py all [--jobs 2]                every ship and place, stored in tools/inspect/found/
    options: --only loose,ends,signs,room,moves,trips,flicker,gaps,parts   --most 30   --out folder   --inside other_tern_in.glb

  loose   something that touches nothing, or a small thing in the air whose only touch is with what is beside it
  ends    a pipe, cable, rod or duct whose cut end stands in open air
  signs   writing that something covers, seen from where a person would read it
  room    a door, drawer, locker, bed, seat or control with no space to open it, or for a person to stand at it
  moves   a moving part that passes through something on its way, in plain sight (swing.py)
  trips   a lip or slot in a floor that people walk on (ground.py, like the next two)
  flicker two surfaces in one plane, where somebody walking can see them
  gaps    a slit to the outside in a closed room of a place
  parts   a part of a ship's outside that leaves a wide slit when shut, comes loose on its way, or opens a hole to the sky (holes.py)

All but `moves` measure moving parts shut. The person is the game's own: 0.30 m to each side and 1.80 m tall (crates/tl-foot/src/state.rs).
"""
import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import ground
import holes
import space
import swing
from space import TOUCH, UP

RADIUS, TALL, STEP, EYE = 0.30, 1.80, 0.30, 1.65
CHECKS = ("loose", "ends", "signs", "room", "moves", "trips", "flicker", "gaps", "parts")
FOUND, KNOWN = Path(__file__).with_name("found"), Path(__file__).with_name("known.json")
LOOSE_BOX = re.compile("crate|tote|carton|drum|case|sack|parcel")
GROWS = re.compile("tree|plant|crop|lettuce|fern|vine|leaf|leaves|foliage|_bed_|garden|shrub|bush|orchard|hedge|grass|flower|herb|reed")
SKIN = re.compile("tile|paint|armour")
HEAP = re.compile("heap|scrap|junk|wreck|pile|rubble")
GLOW = re.compile("^(light|lamp|glass|glow|screen_ink)")


def spot(p):
    return [round(float(x), 2) for x in p]


def row(check, what, s, i, at, **more):
    return dict(check=check, what=what, part=s.label(i), at=spot(at), **more)


def finders(s, ids):
    """Boxes of many pieces at once, for quick neighbour searches."""
    return s.lo[ids], s.hi[ids]


# ---- (a) loose things -------------------------------------------------------------------------------------------
def contacts(s, quick=False):
    """Every pair of pieces that touch or cross: arrays i, j, where, and the way j's face looks."""
    T, own = s.T, s.piece
    mid = T.mean(1)
    out = []

    def keep(o, d, far, who, idx=None):
        h, t = s.cast(o, d, far, own=who)
        g = h >= 0
        out.append((who[g], s.piece[h[g]], (o + d * t[:, None])[g], s.n[h[g]]))

    for w in ((1/3, 1/3, 1/3), (.96, .02, .02), (.02, .96, .02), (.02, .02, .96))[:1 if quick else 4]:
        p = T[:, 0] * w[0] + T[:, 1] * w[1] + T[:, 2] * w[2]
        for sign in (1, -1):
            keep(p + s.n * sign * 1e-5, s.n * sign, TOUCH, own)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        d = T[:, b] - T[:, a]
        l = np.linalg.norm(d, axis=1)
        g = l > 0.002
        keep(T[g, a] + (mid - T[:, a])[g] * 1e-3, d[g] / l[g, None], l[g], own[g])
    return [np.concatenate(x) for x in zip(*out)]


def moving(s):
    """Which pieces belong to parts that move."""
    names = s.names.astype(str)
    if s.kind == "ship":
        parts = {m["part"] for m in s.data.get("motions", [])} | {q["name"] for q in s.data.get("doors", [])}
        parts |= {x for t in s.data.get("turrets", []) for x in (t["turn"], t["gun"])}
        return np.isin(np.char.replace(names, "out:", ""), list(parts)) | np.char.startswith(names, "unit_")
    return np.isin(np.char.replace(names, "own:", ""), [q["name"] for q in s.data.get("points", []) if q.get("moves")])


def groups(k, a, b):
    """Which pieces hang together."""
    root = np.arange(k)

    def find(x):
        while True:
            y = root[x]
            if np.array_equal(x, y):
                return x
            root[x] = root[y]
            x = root[x]

    while len(a):
        x, y = find(a), find(b)
        d = x != y
        if not d.any():
            break
        np.minimum.at(root, np.maximum(x[d], y[d]), np.minimum(x[d], y[d]))
    return find(np.arange(k))


def visited(s, at, reach=12.0, height=4.0):
    """True near where people walk in a place: its arrival points, doors, controls and residents. Ships are all near."""
    at = np.atleast_2d(at)
    if s.kind == "ship":
        return np.ones(len(at), bool)
    p = space.people(s.data)
    if not len(p):
        return np.ones(len(at), bool)
    v = at[:, None] - p[None]
    return ((np.hypot(v[..., 0], v[..., 2]) < reach) & (np.abs(v[..., 1] - 1) < height)).any(1)


def once(rows):
    """The same fault on every copy of a piece is one fault, with a count."""
    out = {}
    for x in rows:
        key = (x["check"], x["what"], re.sub(r"[#\d].*?(?=[@/]|$)", "", x["part"]), str([round(v, 1) for v in x.get("size", [x.get("thick", 0), x.get("long", 0)])]))
        if x["check"] in ("signs", "room") and key[2].startswith(("rooms/", "small_", "out:", "own:")):
            key += (str(x["at"]),)
        if key in out:
            out[key]["times"] = out[key].get("times", 1) + 1
        else:
            out[key] = x
    return list(out.values())


def seen(s, pts, own, reach=0.6):
    """Share of ways out of a thing that are open: a thing sealed inside another cannot be seen."""
    n = 24
    i = np.arange(n) + .5
    phi, th = np.arccos(1 - 2 * i / n), np.pi * (1 + 5 ** .5) * i
    d = np.c_[np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)]
    o = np.repeat(pts, n, 0)
    h, _ = s.cast(o, np.tile(d, (len(pts), 1)), reach, skip=own)
    return float((h < 0).mean())


def loose(s, touch=None):
    a, b, where, face = touch or contacts(s)
    k = s.count
    root = groups(k, a, b)
    weight = np.bincount(root, s.skin, minlength=k)
    ids = np.argsort(root, kind="stable")
    at = np.searchsorted(root[ids], np.arange(k + 1))
    out = []
    sizes = s.hi - s.lo
    swings = moving(s)
    # everything standing by itself, small against the building, and near something
    for g in np.flatnonzero(weight):
        of = ids[at[g]:at[g + 1]]
        lo, hi = s.lo[of].min(0), s.hi[of].max(0)
        if g == weight.argmax() or max(hi - lo) > 2.5 or max(hi - lo) < 0.02 or weight[g] < 4e-4:
            continue
        if swings[of].mean() > .5:                                        # a door or a leg hangs on a hinge with a gap round it
            continue
        if GROWS.search(s.label(of[s.skin[of].argmax()])) or not visited(s, (lo + hi) / 2)[0]:
            continue
        big = of[s.skin[of].argmax()]
        pts = np.concatenate([s.points(i)[:40] for i in of[:30]])
        own = np.zeros(k, bool); own[of] = True
        gap, near = 9.0, -1
        for d in np.vstack([np.eye(3), -np.eye(3)]):
            h, t = s.cast(pts, d, 1.5, skip=own)
            if (h >= 0).any() and t[h >= 0].min() < gap:
                q = np.flatnonzero(h >= 0)[t[h >= 0].argmin()]
                gap, near = float(t[q]), int(s.piece[h[q]])
        if hi[1] - lo[1] < .006 and gap < .015:                            # paint on a floor
            continue
        if (np.diff(s.at)[of] <= 6).all() and (s.mat[of] == "cloth").all():               # leaves
            continue
        if gap < (.04 if GLOW.match(s.mat[big]) else .02 if max(hi - lo) > .6 else .008) or seen(s, pts[:: max(1, len(pts) // 12)], own) < 0.12:
            continue
        out.append(row("loose", "touches nothing", s, big, (lo + hi) / 2, size=spot(hi - lo), gap=round(gap, 3), nearest=s.label(near) if near >= 0 else "", pieces=len(of)))
    # rows of upright things with nothing under them
    small = np.flatnonzero((sizes.max(1) < .5) & (sizes[:, 1] > .07) & (sizes[:, 1] < .45) & (sizes[:, [0, 2]].max(1) < .32) & (sizes[:, [0, 2]].min(1) > .008) & (s.skin > .008))
    isup = np.zeros(k, bool)
    flat = np.abs(face[:, 1]) > .7
    low = where[:, 1] < s.lo[a, 1] + .012
    isup[a[flat & low & (sizes[b][:, [0, 2]].min(1) > .5 * sizes[a][:, [0, 2]].min(1))]] = True
    flat2 = np.abs(face[:, 1]) > .7
    lowb = np.abs(where[:, 1] - s.lo[b, 1]) < .012                     # seen from the shelf's side
    isup[b[flat2 & lowb & (sizes[a][:, [0, 2]].min(1) > .5 * sizes[b][:, [0, 2]].min(1))]] = True
    cand = []
    writing = letters(s)
    for i in small:
        if isup[i] or writing[i]:
            continue
        # a flat bottom that covers its own footprint, with air under it
        m = s.mine(i)
        down = (s.n[m][:, 1] < -.95) | (s.n[m][:, 1] > .95)
        foot = s.area[m][down & (s.T[m][:, :, 1].max(1) < s.lo[i, 1] + .004)].sum()
        if foot < .45 * sizes[i, 0] * sizes[i, 2]:
            continue
        # sideways it is thin and deep, as a book is
        c = (s.lo[i] + s.hi[i]) / 2
        gx, gz = np.meshgrid([-.3, 0, .3], [-.3, 0, .3])
        o = np.c_[c[0] + gx.ravel() * sizes[i, 0], np.full(9, s.lo[i, 1] - 1e-4), c[2] + gz.ravel() * sizes[i, 2]]
        h, _ = s.cast(o, -UP, .012, own=np.full(9, i))
        if (h >= 0).mean() < .3:
            cand.append(i)
    if cand:
        cand = np.array(cand)
        lo, hi = s.lo[cand], s.hi[cand]
        x, y = np.nonzero(((lo[:, None] < hi[None] + .02) & (hi[:, None] > lo[None] - .02)).all(2) & (np.abs(lo[:, None, 1] - lo[None, :, 1]) < .004))
        g = groups(len(cand), x, y)
        for r in np.unique(g):
            of = cand[g == r]
            if len(of) < 3:
                continue
            l, h = s.lo[of].min(0), s.hi[of].max(0)
            own = np.zeros(k, bool); own[of] = True
            for j in np.flatnonzero(((s.lo > l - .02) & (s.hi < h + .02)).all(1)):
                own[j] = True
            if seen(s, (s.lo[of] + s.hi[of]) / 2 + [0, .12, 0], own) < .12:
                continue
            o = (s.lo[of] + s.hi[of]) / 2; o[:, 1] = s.lo[of, 1]
            p, t = s.cast(o, -UP, 3, skip=own)
            out.append(row("loose", "row with nothing under it", s, of[0], (l + h) / 2, size=spot(h - l), gap=round(float(t.min()), 3), pieces=len(of)))
    return out


# ---- (b) pipe ends ----------------------------------------------------------------------------------------------
def caps(s, i):
    """Round flat ends of one piece: centre, radius, way out, and how long the straight behind it is."""
    m = s.mine(i)
    T, n = s.T[m], s.n[m]
    if len(T) < 12:
        return []
    key = np.round(T.reshape(-1, 3) / 1e-4).astype(np.int64)
    _, first, v = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = v.reshape(-1, 3); V = T.reshape(-1, 3)[first]
    out = []
    c0 = (V.min(0) + V.max(0)) / 2
    # flat caps
    k = np.unique(np.c_[np.round(np.abs(n) * 100), np.round(np.abs((T[:, 0] * n).sum(1)) * 1000)].astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    count = np.bincount(k)
    rings = []
    for g in np.flatnonzero((count >= 4) & (count <= 64)):
        t = np.flatnonzero(k == g)
        ids = np.unique(v[t])
        rings.append((ids, t))
    # open mouths
    e = np.sort(np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]]), axis=1)
    u, cnt = np.unique(e, axis=0, return_counts=True)
    edge = u[cnt == 1]
    if 6 <= len(edge) <= 400:
        g = groups(len(V), edge[:, 0], edge[:, 1])
        for r in np.unique(g[edge[:, 0]]):
            rings.append((np.flatnonzero(g == r), np.zeros(0, int)))
    for ids, t in rings:
        p = V[ids]
        c = p.mean(0)
        q = p - c
        r = np.linalg.norm(q, axis=1)
        rim = r > .5 * r.max()
        if rim.sum() < 6 or r[rim].min() < .96 * r.max() or not .003 < r.max() < .2:
            continue
        _, w, ax = np.linalg.svd(q[rim], full_matrices=False)
        if w[2] > .02 * w[0] or w[1] < .9 * w[0]:
            continue
        ax = ax[2]
        side = np.isin(v, ids[rim]).any(1)
        side[t] = False
        side &= np.abs(n @ ax) < .2                                        # walls that run straight back
        if side.sum() < rim.sum():
            continue
        back = T[side].reshape(-1, 3)
        along = (back - c) @ ax
        far = along[np.abs(along).argmax()]
        reach = np.linalg.norm(back - c - along[:, None] * ax, axis=1).max()
        if reach > 1.25 * r.max():
            continue
        out.append((c, float(r.max()), -ax * np.sign(far), float(abs(far)), not len(t)))
    return out


def ducts(s):
    """Square ducts and boxed beams overhead whose end is open to the room."""
    size, tris = s.hi - s.lo, np.diff(s.at)
    lit = np.array([bool(GLOW.match(m)) for m in s.mat])
    glo, ghi = s.lo[lit], s.hi[lit]
    out, swings = [], moving(s)
    for i in np.flatnonzero((size.max(1) > 1) & (size[:, 1] < .9) & (size[:, 1] > .08) & (tris >= 12) & (tris <= 400) & ~lit & ~swings):
        if SKIN.match(s.mat[i]) and str(s.names[i]).startswith("out:"):
            continue
        T = s.T[s.mine(i)]
        e = (T - np.roll(T, 1, 1)).reshape(-1, 3)
        l = np.linalg.norm(e, axis=1)
        e, l = e[l > .3], l[l > .3]
        if not len(e):
            continue
        d = e / l[:, None]
        same = np.abs(d @ d.T) > .9999                                         # the way most long edges run
        w = d[(same * l).sum(1).argmax()]
        if abs(w[1]) > .05:
            continue
        side = np.cross(UP, w); side /= np.linalg.norm(side)
        V = T.reshape(-1, 3) @ np.array([w, side, UP]).T
        lo, hi = V.min(0), V.max(0)
        L, a, b = hi - lo
        if not (L > max(1, 4 * max(a, b)) and .08 < min(a, b) and max(a, b) < min(.9, 2.6 * min(a, b))):
            continue
        if not .8 < s.skin[i] / (2 * (L * a + L * b + a * b)) < 1.25:          # a plain box
            continue
        if ((glo < s.hi[i] + .03) & (ghi > s.lo[i] - .03)).all(1).any():       # a lamp's housing
            continue
        M = np.array([w, side, UP])
        for sign in (1, -1):
            c = np.array([hi[0] if sign > 0 else lo[0], (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
            u, v = np.meshgrid([-.4, 0, .4], [-.4, 0, .4])
            face = np.c_[np.full(9, c[0]), c[1] + u.ravel() * a, c[2] + v.ravel() * b] @ M
            u, v = np.array([(-.5, -.3), (-.5, .3), (.5, -.3), (.5, .3), (-.3, -.5), (.3, -.5), (-.3, .5), (.3, .5)]).T
            rim = np.c_[np.full(8, c[0]), c[1] + u * (a + .012), c[2] + v * (b + .012)] @ M
            o = w * sign
            if (s.cast(face - o * .003, o, .04, own=np.full(9, i))[0] >= 0).mean() > .3 or (s.cast(rim - o * .3, o, .34, own=np.full(8, i))[0] >= 0).mean() > .4:
                continue
            at = c @ M
            down = s.cast(at - UP * (b / 2 + .01), -UP, 6, own=[i])
            if down[1][0] < 1.7 or down[0][0] < 0 or not visited(s, at)[0]:
                continue
            h, free = s.cast(at + o * .003, o, 3.0, own=[i])
            free, kin = float(free[0]), h[0] >= 0 and re.split("[#@]", str(s.names[s.piece[h[0]]]))[0] == re.split("[#@]", str(s.names[i]))[0]
            below = s.cast(np.array([at - o * x - UP * (b / 2 - .005) for x in (.04, .12, .25)]), -UP, .04, own=np.full(3, i))[0] >= 0
            above = s.cast(np.array([at - o * L * x + UP * (b / 2 - .005) for x in (.1, .3, .5, .7, .9)]), UP, .04, own=np.full(5, i))[0] >= 0
            if below.any() or kin and "#" in str(s.names[i]) or above.mean() > .5 and free > .6:      # on a post, the next one along, or a trim on a ceiling
                continue
            own = np.zeros(s.count, bool); own[i] = True
            if free < .04 or free > 2.9 and s.kind == "place" or seen(s, (at + o * .01)[None], own, .5) < .3:
                continue
            out.append(row("ends", "duct or boxed beam ends in the air", s, i, at, thick=round(float(max(a, b)), 2), long=round(float(L), 2), points=spot(o), free=round(free, 2)))
    return out


def ends(s):
    out, size = ducts(s), s.hi - s.lo
    long = np.linalg.norm(size, axis=1)
    rows, swings, names = [], moving(s), s.names.astype(str)
    for i in np.flatnonzero((long > .3) & (np.diff(s.at) < 20000)):
        if GLOW.match(s.mat[i]):
            continue
        shell = s.kind == "ship" and names[i].startswith("out:") and SKIN.match(s.mat[i])
        for c, r, d, straight, hollow in caps(s, i):
            if long[i] < 12 * r or straight < 2 * r or shell or HEAP.search(names[i]):
                continue
            if not hollow and (long[i] < 1 and r < .016 or swings[i] and r < .05):       # the solid tip of a handle, a chair leg, a gear strut
                continue
            rows.append((i, c, r, d, straight))
    if not rows:
        return out
    # does something close the end, or wrap round it?
    I = np.array([x[0] for x in rows]); C = np.array([x[1] for x in rows]); R = np.array([x[2] for x in rows]); D = np.array([x[3] for x in rows])
    side = np.cross(D, np.where(np.abs(D[:, :1]) < .8, [[1.0, 0, 0]], [[0, 1.0, 0]])); side /= np.linalg.norm(side, axis=1)[:, None]
    other = np.cross(D, side)
    a = np.arange(8) * math.pi / 4
    turn = side[:, None] * np.cos(a)[None, :, None] + other[:, None] * np.sin(a)[None, :, None]
    m = len(rows)
    own = np.repeat(I, 8)
    d8 = np.repeat(D, 8, 0)
    back = np.minimum(3 * R, .10)
    ahead = np.maximum(.02, .6 * R)
    o = C[:, None] + turn * (R * 1.12 + .0015)[:, None, None] - (D * back[:, None])[:, None]
    round_ = (s.cast(o.reshape(-1, 3), d8, np.repeat(back + ahead, 8), own=own)[0] >= 0).reshape(m, 8).mean(1)
    o = C[:, None] + turn * (R * .6)[:, None, None] - D[:, None] * .003
    ahead_ = (s.cast(o.reshape(-1, 3), d8, np.repeat(ahead + .003, 8), own=own)[0] >= 0).reshape(m, 8).mean(1)
    o = C[:, None] + turn * (R + .001)[:, None, None] - (D * (.5 * back)[:, None])[:, None]
    wrap = (s.cast(o.reshape(-1, 3), turn.reshape(-1, 3), np.repeat(np.minimum(R, .03) + .004, 8), own=own)[0] >= 0).reshape(m, 8).mean(1)
    # room in front of the end, so that somebody could look at it
    free = s.cast(C + D * .002, D, 3.0, own=I)[1]
    # a pipe that goes through a sign, or stops against one
    writing = np.zeros(s.count, bool)
    for ids, w in signs(s):
        writing[ids] = True
        lo, hi = s.lo[ids].min(0) - .004, s.hi[ids].max(0) + .004
        c = (lo + hi) / 2
        h, _ = s.cast(np.array([c + w * .03, c - w * .03]), np.array([-w, w]), .06, skip=writing)
        back = s.piece[h[h >= 0]]
        writing[[b for b in back if s.size(b).max() < 2.5 * max(hi - lo)]] = True
    o = C[:, None] + turn * (R * 1.05 + .0005)[:, None, None] - (D * .25)[:, None]
    h, _ = s.cast(o.reshape(-1, 3), d8, .27, own=own)
    sign = (np.where(h >= 0, writing[s.piece[np.maximum(h, 0)]], False)).reshape(m, 8).mean(1)
    for j in np.flatnonzero(sign >= .4):
        if long[I[j]] > 1:
            out.append(row("ends", "pipe runs into a sign", s, I[j], C[j], thick=round(2 * float(R[j]), 3), long=round(float(long[I[j]]), 2), points=spot(D[j])))
    open_ = (round_ < .4) & (ahead_ < .4) & (wrap < .6) & (free > .03) & (sign < .4)
    # a straight rod cut off at both ends is a rail; anything longer or bent, or open at one end, is a pipe
    straight = np.array([x[4] for x in rows]) > .97 * long[I]
    open_ &= visited(s, C)
    drop = s.cast(C, -UP, 1.0, own=I)[1]
    for j in np.flatnonzero(open_):
        i = I[j]
        ownm = np.zeros(s.count, bool); ownm[i] = True
        if seen(s, C[j:j + 1] + D[j] * .01, ownm, .5) < .3:
            continue
        if free[j] < .08 and abs(D[j][1]) > .9:
            kind = "post stops short"
        elif s.kind == "place" and not straight[j] and drop[j] < R[j] + .03 and abs(D[j][1]) < .5:
            kind = "hose or pipe on the floor has a bare end"
        elif straight[j] and long[i] < (5 if R[j] < .035 else 2.6):
            kind = "rail or rod has a bare cut end"
        elif long[i] < 1:
            kind = "short arm, hose or strut has a bare end"
        else:
            kind = "pipe ends in the air" if R[j] > .009 else "thin pipe or cable ends in the air"
        out.append(row("ends", kind, s, i, C[j], thick=round(2 * float(R[j]), 3), long=round(float(long[i]), 2), points=spot(D[j]), free=round(float(free[j]), 2)))
    return out


# ---- where a person can stand -----------------------------------------------------------------------------------
_a = np.arange(8) * math.pi / 4
RING = np.r_[np.zeros((1, 2)), np.c_[np.cos(_a), np.sin(_a)] * RADIUS * .55, np.c_[np.cos(_a), np.sin(_a)] * RADIUS * .97]


def floors(s, xz, y, down=.6, up=.7, skip=None):
    """Height of the floor under each point, looking down from y + up. NaN where there is none."""
    o = np.c_[xz[:, 0], np.broadcast_to(y, len(xz)) + up, xz[:, 1]]
    h, t = s.cast(o, -UP, up + down, skip=skip)
    ok = (h >= 0) & (np.abs(s.n[np.maximum(h, 0), 1]) > .7)
    return np.where(ok, o[:, 1] - t, np.nan)


def stands(s, xz, y, skip=None, tall=TALL):
    """True where a person fits on a floor near height y. Also the floor height."""
    f = floors(s, xz, y, skip=skip)
    ok = ~np.isnan(f)
    q = np.flatnonzero(ok)
    if len(q):
        o = np.c_[xz[q, 0], f[q] + STEP, xz[q, 1]]
        n = len(RING)
        p = np.repeat(o, n, 0); p[:, [0, 2]] += np.tile(RING, (len(q), 1))
        h, _ = s.cast(p, UP, tall - STEP, skip=skip)
        good = (h < 0).reshape(-1, n).all(1)
        for lift in (.1, .5, .9, 1.3):                                        # and nothing sticks into the body from one side
            if lift + STEP > tall:
                continue
            c = np.repeat(o + [0, lift, 0], 8, 0)
            h, _ = s.cast(c, np.tile(np.c_[np.cos(_a), np.zeros(8), np.sin(_a)], (len(q), 1)), RADIUS * .97, skip=skip)
            good &= (h < 0).reshape(-1, 8).all(1)
        ok[q] = good
    return ok, f


# ---- (c) signs --------------------------------------------------------------------------------------------------
def signs(s):
    """Lines of raised letters and printed sheets: centre, way they face, half width and height, pieces."""
    size = s.hi - s.lo
    tris = np.diff(s.at)
    up = size[:, 1]
    # way each piece faces: its biggest upright face
    cand = np.flatnonzero((up > .02) & (up < 2.5) & (size.max(1) < 3) & (tris < 3000) & (tris >= 2))
    letters, sheets = [], []
    for i in cand:
        m = s.mine(i)
        n, a = s.n[m], s.area[m]
        printed = s.mat[i].startswith("print_") and "shadow" not in s.mat[i]
        if not printed and (tris[i] < 8 or up[i] > 1.2):
            continue
        w = np.zeros(3)
        flat = np.abs(n[:, 1]) < .35
        if not flat.any():
            continue
        f = n[flat][a[flat].argmax()]
        w = f / np.linalg.norm(f)
        V = s.T[m].reshape(-1, 3)
        deep = np.ptp(V @ w)
        front = a[np.abs(n @ w) > .95].sum()
        if printed:
            if s.skin[i] > .02 and up[i] > .18 and not LOOSE_BOX.search(s.names[i]):
                sheets.append((i, n[(n @ w) > .5].mean(0) if ((n @ w) > .5).any() else w))
        elif deep < min(.03, .3 * up[i]) and front > .35 * s.skin[i]:
            letters.append((i, w))
    out = [(np.array([i]), w / np.linalg.norm(w)) for i, w in sheets]
    if len(letters) > 3:
        ids = np.array([x[0] for x in letters]); w = np.array([x[1] for x in letters])
        w *= np.where(np.abs(w[:, :1]) > .5, np.sign(w[:, :1]), np.where(w[:, 2:] < 0, -1, 1))
        c, h = (s.lo[ids] + s.hi[ids]) / 2, up[ids]
        o = np.argsort(c[:, 1], kind="stable")
        ids, w, c, h = ids[o], w[o], c[o], h[o]
        a, b = [], []
        for x in range(len(ids)):
            y = np.arange(x + 1, np.searchsorted(c[:, 1], c[x, 1] + .5 * h[x]))
            if not len(y):
                continue
            v = c[y] - c[x]
            g = (np.linalg.norm(v, axis=1) < 1.7 * h[x] + .01) & (np.abs(v @ w[x]) < .006) & ((w[y] @ w[x]) > .97) & (np.abs(h[y] / h[x] - 1) < .5)
            a.extend([x] * g.sum()); b.extend(y[g])
        r = groups(len(ids), np.array(a, int), np.array(b, int))
        for g in np.unique(r):
            of = r == g
            if of.sum() >= 4 and np.median(h[of]) > .025 and np.ptp(np.r_[s.lo[ids[of], 1], s.hi[ids[of], 1]]) < 2.2 * np.median(h[of]) and len(set(np.diff(s.at)[ids[of]])) > 2 and np.diff(s.at)[ids[of]].mean() > 14:
                out.append((ids[of], w[of].mean(0) / np.linalg.norm(w[of].mean(0))))
    return out


def in_rooms(s, i, eyes):
    """A label inside a ship is read from inside the ship."""
    rooms = s.data.get("rooms", [])
    if s.kind != "ship" or str(s.names[i]).startswith("out:") or not rooms:
        return np.ones(len(eyes), bool)
    lo, hi = np.array([r["min"] for r in rooms]), np.array([r["max"] for r in rooms])
    return ((eyes[:, None] > lo - .1) & (eyes[:, None] < hi + [.1, .6, .1])).all(2).any(1)


def letters(s):
    out = np.zeros(s.count, bool)
    for ids, _ in signs(s):
        out[ids] = True
    return out


def look(s, ids, own, p, c, w, wide):
    """Share of a sign hidden from where people can stand on one side of it, what hides it, and from how many places."""
    side = np.cross(UP, w)
    eyes = []
    for far in (1.0, 1.7, 2.6):
        far *= max(1, wide)
        for t in (-.45, 0, .45):
            eyes.append(c + w * far * math.cos(t) + side * far * math.sin(t))
    eyes = np.array(eyes)
    # the floor there: look down from the sign's own height, or from head height if it hangs high
    start = np.full(len(eyes), c[1])
    o = eyes.copy(); o[:, 1] = start
    h, t = s.cast(o, -UP, 5.0, skip=own)
    ok = (h >= 0) & (np.abs(s.n[np.maximum(h, 0), 1]) > .7)
    if not ok.any():
        return None
    y = np.where(ok, start - t, 0)
    fit, f = stands(s, eyes[:, [0, 2]], y)
    eyes[:, 1] = np.where(np.isnan(f), y, f) + EYE
    use = np.flatnonzero(ok & fit & in_rooms(s, ids[0], eyes))
    if not len(use):
        return None
    E = np.repeat(eyes[use], len(p), 0)
    P = np.tile(p + w * .006, (len(use), 1))
    hit = s.clear(E, P, skip=own).reshape(len(use), -1)
    # only things near the sign cover it: a wall between is another room
    share, by, seenfrom = [], [], 0
    for v in range(len(use)):
        x = hit[v][hit[v] >= 0]
        f = len(x) / hit.shape[1]
        if f > .8:
            q = np.bincount(x).argmax()
            gap = np.max(np.r_[s.lo[q] - c, c - s.hi[q], 0])
            if gap > .5 or s.size(q).max() > 2.5:
                continue
        share.append(f); by.extend(x)
    if not share:
        return None
    return float(np.mean(share)), int(np.bincount(np.array(by)).argmax()) if by else int(ids[0]), len(share), w


def covered(s):
    out = []
    clear = np.char.startswith(s.mat.astype(str), "glass") | np.char.startswith(s.mat.astype(str), "print_")
    clear |= np.array([bool(GROWS.search(s.label(i))) for i in range(s.count)]) if s.count < 60000 else False
    for ids, w in signs(s):
        if LOOSE_BOX.search(s.names[ids[0]]) or (s.hi[ids].max(0) - s.lo[ids].min(0)).max() < .25 or not visited(s, s.lo[ids[0]])[0]:
            continue
        T = np.concatenate([s.T[s.mine(i)] for i in ids[:60]])
        a = np.concatenate([s.area[s.mine(i)] for i in ids[:60]])
        rng = np.random.default_rng(1)
        t = rng.choice(len(T), 60, p=a / a.sum())
        u = np.sort(rng.random((60, 2)), 1)
        p = T[t, 0] * u[:, :1] + T[t, 1] * (u[:, 1:] - u[:, :1]) + T[t, 2] * (1 - u[:, 1:])
        c = (p.min(0) + p.max(0)) / 2
        w = np.array([w[0], 0, w[2]])
        if np.linalg.norm(w) < .5:
            continue
        w /= np.linalg.norm(w)
        wide = max(np.ptp(p @ np.cross(UP, w)), np.ptp(p[:, 1]))
        own = np.zeros(s.count, bool); own[ids] = True
        own |= clear
        sides = [(float((s.cast(p + face * .004, face, .05, skip=own)[0] < 0).mean()), face) for face in (w, -w)]
        most = max(x for x, _ in sides)
        tries = [look(s, ids, own, p, c, face, wide) for x, face in sides if x > most - .1]
        tries = [x for x in tries if x is not None]                        # writing seen from both sides counts at its best
        if tries and min(x[0] for x in tries) > .12:
            m, q, n, face = min(tries, key=lambda x: x[0])
            size = [round(float(np.ptp(p @ np.cross(UP, face))), 2), round(float(np.ptp(p[:, 1])), 2)]
            out.append(row("signs", "something covers it", s, ids[0], c, size=size, hidden=round(m, 2), faces=spot(face), by=s.label(q), by_at=spot((s.lo[q] + s.hi[q]) / 2), views=n))
    return out


# ---- (d) room to use --------------------------------------------------------------------------------------------
def around(at, w, near=.3, far=1.15, wide=.75):
    """Floor points in front of something."""
    side = np.array([-w[2], 0, w[0]])
    d, l = np.meshgrid(np.arange(near, far + .01, .12), np.arange(-wide, wide + .01, .15))
    q = at + w * d.ravel()[:, None] + side * l.ravel()[:, None]
    return q[:, [0, 2]], d.ravel(), l.ravel()


def level(v):
    v = np.array([v[0], 0, v[2]], float)
    n = np.linalg.norm(v)
    return v / n if n > .3 else None


def reachable(s, at, w, y, reach, skip=None):
    """Can somebody stand (or kneel) in front of a point and see it?"""
    if w is None:
        a = np.arange(16) * math.pi / 8
        xz = np.concatenate([np.c_[np.cos(a), np.sin(a)] * r for r in np.arange(.3, max(reach, .5) + .01, .2)]) + np.array([at[0], at[2]])
    else:
        xz, _, _ = around(at, w, .25, max(reach, .5), .6)
    fit, f = stands(s, xz, y, skip=skip)
    if not fit.any():
        kneel, f2 = stands(s, xz, y, skip=skip, tall=1.2)
        if not kneel.any():
            return "nowhere to stand"
        fit, f = kneel, f2
    q = np.flatnonzero(fit)
    aim = at + (w * .06 if w is not None else UP * .06)
    ok = np.zeros(len(q), bool)
    for eye in (1.6, 1.1):
        e = np.c_[xz[q, 0], f[q] + eye, xz[q, 1]]
        ok |= s.clear(e, np.broadcast_to(aim, e.shape), skip=skip) < 0
    return None if ok.any() else "out of sight from where you can stand"


def fronts(s):
    """Drawers and cupboard doors that do not move: a flat upright panel with a handle on it."""
    size = s.hi - s.lo
    big, mid, thin = np.sort(size, 1)[:, 2], np.sort(size, 1)[:, 1], np.sort(size, 1)[:, 0]
    flat = np.minimum(size[:, 0], size[:, 2])
    panel = np.flatnonzero((flat < .05) & (size[:, 1] > .06) & (size[:, 1] < 2.1) & (np.maximum(size[:, 0], size[:, 2]) > .15) & (np.maximum(size[:, 0], size[:, 2]) < 1.3))
    knob = np.flatnonzero((big > .03) & (big < .6) & (mid < .09) & (thin > .003) & (np.diff(s.at) >= 12) & ~letters(s))
    if not len(panel) or not len(knob):
        return []
    kl, kh = finders(s, knob)
    out = []
    for i in panel:
        if re.match("glass|window|light|lamp|screen|print", s.mat[i]):
            continue
        ax = 0 if size[i, 0] < size[i, 2] else 2
        al = 2 - ax
        if size[i, ax] > .3 * size[i, al]:
            continue
        inside = ((kl[:, al] > s.lo[i, al] - .003) & (kh[:, al] < s.hi[i, al] + .003) & (kl[:, 1] > s.lo[i, 1] - .003) & (kh[:, 1] < s.hi[i, 1] + .003)) & (knob != i)
        for sign in (1, -1):
            face = s.hi[i, ax] if sign > 0 else s.lo[i, ax]
            a = (kl[:, ax] - face) if sign > 0 else (face - kh[:, ax])
            b = (kh[:, ax] - face) if sign > 0 else (face - kl[:, ax])
            k = knob[inside & (a < .03) & (a > -.03) & (b > .012) & (b < .09)]
            if 1 <= len(k) <= 8 and not LOOSE_BOX.search(s.names[i]) and size[i, 1] > .1 and size[i, al] > .18:
                bars = k[big[k] > 2.5 * mid[k]]
                m = s.mine(i)
                face_ = s.area[m][np.abs(s.n[m][:, ax]) > .95].sum()
                if not 1 <= len(bars) <= 2 or face_ < 1.5 * size[i, 1] * size[i, al]:
                    continue                                                   # a board with tools on it, a flange, a seat back
                w = np.zeros(3); w[ax] = sign
                grip = bars[big[bars].argmax()]
                out.append((i, w, k, grip))
                break
    return out


def room(s):
    out, d = [], s.data
    names = s.names.astype(str)
    use = lambda what, i, at, why, **k: out.append(dict(check="room", what=f"{what}: {why}", part=s.label(i) if i is not None and i >= 0 else "", at=spot(at), **k))
    glass = np.char.startswith(s.mat.astype(str), "glass")

    soft = np.array([bool(re.match("canvas|cloth|linen|wool|curtain|fabric|blanket|leather", m)) for m in s.mat])

    # drawers and cupboards that are only drawn
    outside = np.char.startswith(names, "out:")
    done = []
    for i, w, k, grip in fronts(s):
        if outside[i]:
            continue
        c = (s.lo[i] + s.hi[i]) / 2
        ax = 0 if abs(w[0]) else 2
        wide, high = s.size(i)[2 - ax], s.size(i)[1]
        drawer = high < .75 * wide
        c[ax] = s.hi[i, ax] if w[ax] > 0 else s.lo[i, ax]
        skip = np.zeros(s.count, bool); skip[[i, *k]] = True
        # small bits on the front (label holder, bolts) go with it
        l, h = s.lo[i] - .004, s.hi[i] + .004
        l[ax] -= .09; h[ax] += .09
        skip |= ((s.lo > l) & (s.hi < h)).all(1)
        skip |= soft
        travel = .35 if drawer else min(wide, .6) * .9
        u, v = np.meshgrid(np.linspace(-.42, .42, 5) * wide, np.linspace(-.38, .38, 4) * high)
        side = np.array([-w[2], 0, w[0]])
        o = c + w * .004 + side * u.ravel()[:, None] + UP * v.ravel()[:, None]
        h, t = s.cast(o, w, travel, skip=skip)
        close = (h >= 0) & (t < .1)
        if close.mean() > (.2 if close.any() and s.size(int(s.piece[h[t.argmin()]])).max() > .45 else .35):                             # something is fixed over it: a panel, not a front
            continue
        what = "drawer" if drawer else "cupboard door"
        f = floors(s, (c + w * .5)[None, [0, 2]], c[1], down=2.2, up=.0, skip=skip)
        if np.isnan(f[0]):
            f = floors(s, (c + w * .3)[None, [0, 2]], c[1], down=2.2, up=.0, skip=skip)
        y = f[0]
        why = None
        if (h >= 0).mean() > .12:
            by = int(s.piece[h[t.argmin()]])
            why = "cannot open" if s.size(by).max() > .45 else "something small stands in the way"
            more = dict(opens=round(float(np.sort(t)[len(t) // 10]), 2), by=s.label(by))
        elif not np.isnan(y):
            xz, dep, lat = around(c, w, .3, travel + .75, wide / 2 + .55)
            clear = (dep > travel + RADIUS - .05) | (np.abs(lat) > wide / 2 + RADIUS - .05)
            base = y
            if c[1] - y > 2.2:
                continue
            fit, ff = stands(s, xz[clear], base, skip=skip)
            fit2 = stands(s, xz[clear], base, skip=skip, tall=1.2)[0] if not fit.any() and c[1] - y < .9 else fit
            if not (fit | fit2).any():
                why, more = "no space to stand once it is open", {}
        if why:
            use(what, i, c, why, size=[round(float(wide), 2), round(float(high), 2)], faces=spot(w), **more)

    if s.kind == "ship":
        rooms = d.get("rooms", [])

        def deck(p):
            for r in rooms:
                if all(r["min"][k] - .05 <= p[k] <= r["max"][k] + .05 for k in range(3)):
                    return r["min"][1]
            return None

        moving = {m["part"] for m in d.get("motions", [])}
        group = defaultdict(set)
        for m in d.get("motions", []):
            group[m["group"]].add(m["part"])
        for q in d.get("doors", []):
            at = np.array(q["pos"], float)
            skip = np.isin(names, [x for p in group[q["group"]] for x in (p, "out:" + p)]) | (names == q["name"]) | (names == "out:" + q["name"])
            if q["size"][1] < 1.5 or "ramp" in q["name"] or "hatch" in q["name"]:
                continue
            both = []
            for w in (np.array([1.0, 0, 0]), np.array([0, 0, 1.0])):
                n = []
                for sign in (1, -1):
                    fit, _ = stands(s, *_door_spots(at, w * sign), skip=skip)
                    n.append(fit.any())
                both.append(n)
            sides = max(both, key=sum)
            if sum(sides) < (1 if "outside" in q["joins"] else 2):
                use("door " + q["name"], None, at, "no space for a person on one side" if sum(sides) else "no space for a person on either side")
        for q in d.get("seats", []):
            sit(s, use, q["name"], np.array(q["pos"], float), level(q["faces"]), deck(q["eye"]), np.array(q["eye"], float))
        for q in d.get("terms", []):
            at = np.array(q["pos"], float)
            y = deck(at)
            if y is None:
                y = at[1] - 1.0
            if q["use"] in ("bed", "bunk", "sleep", "medical_bed", "patients", "rest"):
                bed(s, use, q["name"], at, y, q["reach"])
                continue
            skip = glass | near(s, at, .12)
            why = reachable(s, at, level(q["faces"]), y, q["reach"], skip)
            if why:
                use(f"control {q['name']}", None, at, why, reach=q["reach"])
    else:
        for q in d.get("points", []):
            at = np.array(q["at"], float)
            if q["kind"] == "door" and q["moves"]:
                door(s, use, q, names)
            elif q["kind"] == "bed":
                bed(s, use, q["name"], at, at[1], q["radius"])
            elif q["kind"] == "terminal":
                why = reachable(s, at, None, at[1], q["radius"], glass | near(s, at, .15))
                if why == "nowhere to stand":
                    use(f"control {q['name']}", None, at, why, reach=q["radius"])
            elif q["kind"] == "seat":
                a = np.arange(16) * math.pi / 8
                xz = np.concatenate([np.c_[np.cos(a), np.sin(a)] * r for r in (.45, .7, .95)]) + at[[0, 2]]
                if not stands(s, xz, at[1])[0].any():
                    use(f"seat {q['name']}", None, at, "nowhere to stand beside it")
                if "pool" not in q["name"] and not somewhere_to_sit(s, at, q["radius"]):
                    use(f"seat {q['name']}", None, at, "nothing to sit on")
    return out


def somewhere_to_sit(s, at, reach):
    """A chair, stool, bench or ledge within reach of the point: something flat lower than a table top, as wide as a hand."""
    a = np.arange(-reach, reach + .01, .1)
    x, z = (v.ravel() for v in np.meshgrid(a, a))
    near = np.hypot(x, z) <= reach
    x, z = x[near], z[near]
    h, t = s.cast(np.c_[at[0] + x, np.full(len(x), at[1] + 1.1), at[2] + z], -UP, 1.1)
    y = 1.1 - t
    return ((h >= 0) & (y > .25) & (y < .7) & (np.abs(s.n[np.maximum(h, 0), 1]) > .8)).sum() >= 3


def _door_spots(at, w):
    side = np.array([-w[2], 0, w[0]])
    q = np.array([at + w * d + side * l for d in (.45, .6, .8, 1.0) for l in (-.2, -.1, 0, .1, .2)])
    return q[:, [0, 2]], at[1]


def near(s, at, r):
    """Small pieces right at a control: its own knob or card."""
    return ((s.lo > at - r * 2) & (s.hi < at + r * 2)).all(1)


def sit(s, use, name, at, w, y, eye):
    if w is None:
        return
    side = np.array([-w[2], 0, w[0]])
    ring = np.array([w * a + side * b for a, b in ((0, 0), (.1, 0), (0, .12), (0, -.12))])
    h, t = s.cast(np.repeat((eye - UP * .35)[None], 4, 0) + ring, UP, .35 + .13)
    if (h >= 0).any():
        i = int(s.piece[h[h >= 0][0]])
        return use(f"seat {name}", i, eye, "head hits something", over=round(float(t.min()) - .35, 2))
    knees = np.array([at + UP * .16 + side * b + w * .18 for b in (-.13, .13)])
    h, t = s.cast(knees, w, .38)
    own = h >= 0
    if own.all():
        i = int(s.piece[h[own][0]])
        return use(f"seat {name}", i, at, "no space for knees", free=round(float(t.max()) + .18, 2))
    a = np.arange(24) * math.pi / 12
    xz = np.concatenate([np.c_[np.cos(a), np.sin(a)] * r for r in (.4, .55, .7, .85, 1.0)]) + at[[0, 2]]
    if not stands(s, xz, y if y is not None else at[1] - .5)[0].any():
        use(f"seat {name}", None, at, "nowhere to stand to get in")


def bed(s, use, name, at, y, reach):
    a = np.arange(24) * math.pi / 12
    xz = np.concatenate([np.c_[np.cos(a), np.sin(a)] * r for r in np.arange(0, max(reach, .9) + .01, .15)]) + at[[0, 2]]
    if not stands(s, xz, y)[0].any():
        return use(f"bed {name}", None, at, "nowhere to stand beside it")


def door(s, use, q, names):
    own = names == "own:" + q["name"]
    if not own.any():
        return
    lo, hi = s.lo[own].min(0), s.hi[own].max(0)
    if (hi - lo)[1] < 1.6 or q["at"][1] < lo[1] - 1.5:
        return
    V = s.T[own[s.piece]].reshape(-1, 3)[:, [0, 2]]
    c = V.mean(0)
    ax = np.linalg.svd((V - c)[:: max(1, len(V) // 4000)], full_matrices=False)[2][1]
    c = (lo + hi) / 2; c[1] = lo[1]
    w = np.array([ax[0], 0, ax[1]])
    ok = [stands(s, *_door_spots(c, w * k), skip=own)[0].any() for k in (1, -1)]
    if not all(ok):
        use(f"door {q['name']}", None, c, "no space for a person on " + ("one side" if any(ok) else "either side"))


# ---- (e) moving parts through things ----------------------------------------------------------------------------
def ship_bodies(s):
    f = s.folder
    return swing.ship_bodies(s, {k: swing.nodes(p) for k, p in (("out:", f / f"{f.name}_out_lod0.glb"), ("", s.inside or f / f"{f.name}_in.glb")) if p.exists()})


def moves(s, bodies=None):
    if bodies is None:
        bodies = ship_bodies(s) if s.kind == "ship" else swing.place_bodies(s)
    worst = {}
    for x in swing.crossings(s, bodies, None if s.kind == "ship" else lambda c: visited(s, c)[0]):
        key = (x["body"].group, str(s.names[x["by"]]))                         # one row for each thing it goes through
        if key not in worst or x["deep"] > worst[key]["deep"]:
            worst[key] = x
    out = []
    for x in worst.values():
        b = x["body"]
        kind = b.group if s.kind == "ship" else b.group.split("_")[0]
        out.append(row("moves", f"{kind} goes through it", s, x["by"], x["at"], mover=b.name, deep=round(x["deep"], 2), open=[round(x[k], 2) for k in ("first", "worst", "last")], size=spot(s.size(x["by"]))))
    return out


def parts(s, bodies=None):
    """(f) what a moving part of a ship's outside leaves open, shut and on its way."""
    if s.kind != "ship":
        return []
    bodies = ship_bodies(s) if bodies is None else bodies
    out = []
    for x in holes.seams(s, bodies):
        if x["wide"] >= holes.TELL:
            out.append(row("parts", f"slit round shut {x['group']}", s, x["by"], x["at"], wide=round(x["wide"], 3), long=round(x["long"], 1)))
    for x in holes.holes(s, bodies):
        if x["kind"] == "off":
            out.append(row("parts", f"{x['group']} comes loose", s, x["by"], x["at"], gap=round(x["gap"], 2), open=x["worst"]))
        else:
            out.append(row("parts", f"hole to the sky behind {x['group']}", s, x["by"], x["at"], area=round(x["size"], 3), open=x["worst"]))
    for x in holes.jets(s, bodies):
        out.append(row("parts", f"flame of {x['engine']} strikes the ship", s, x["by"], x["at"], share=round(x["share"], 2), far=round(x["far"], 2), open=x["how"]))
    for x in holes.sunk(s):
        out.append(row("parts", f"{x['engine']} is sunk in the hull", s, x["by"], x["at"], share=round(x["share"], 2)))
    for x in holes.buried(s, bodies):
        out.append(row("parts", f"{x['engine']} is filled by something near its mouth", s, x["by"], x["at"], deep=round(x["deep"], 2)))
    for x in holes.pokes(s, bodies):
        what = "sticks out through its shut door" if x["kind"] == "shut" else "cuts through its own door"
        out.append(row("parts", f"{x['part'][4:]} {what}", s, x["by"], x["at"], deep=round(x["deep"], 3), open=x["open"]))
    return out


# ---- running them -----------------------------------------------------------------------------------------------
def run(what, only=CHECKS, inside=None):
    kind, name = what.split(":")
    t = time.time()
    s = space.ship(name, inside) if kind == "ship" else space.place(name)
    out, feet = [], None
    if {"trips", "flicker"} & set(only):
        feet = ground.walk(s, ground.skips(s))
    of = {"loose": loose, "ends": ends, "signs": covered, "room": room, "moves": moves, "gaps": ground.gaps, "parts": parts,
          "trips": lambda s: ground.trips(s, feet, ground.skips(s), row), "flicker": lambda s: ground.flicker(s, feet, row)}
    for c in only:
        out += once(of[c](s))
    return out, round(time.time() - t, 1)


def every():
    return [f"ship:{p.name}" for p in sorted(space.SHIPS.iterdir()) if (p / f"{p.name}.json").exists() and (p / f"{p.name}_out_lod0.glb").exists()] + \
        [f"place:{p.stem}" for p in sorted(space.PLACES.glob("*.json")) if "instances" in json.loads(p.read_text())]


def digest(what):
    """Changes when any file the model is made of does."""
    kind, name = what.split(":")
    if kind == "ship":
        files = [space.SHIPS / name / f for f in (f"{name}.json", f"{name}_in.glb", f"{name}_out_lod0.glb")]
    else:
        kits = {s["kit"] for s in json.loads((space.PLACES / f"{name}.json").read_text())["instances"]}
        files = [space.PLACES / f for f in (f"{name}.json", f"{name}.glb", *(f"{k}.glb" for k in sorted(kits)))]
    h = hashlib.sha1()
    for f in files:
        if f.exists():
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


def count(found):
    return {c: sum(x["check"] == c for x in found) for c in CHECKS}


def limit(jobs, everything=False, lower=False):
    """Fails if a model that changed has more finds than known.json allows. Returns the exit code."""
    known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {}
    now = {w: digest(w) for w in every()}
    todo = [w for w in now if everything or known.get(w, {}).get("files") != now[w]]
    print(f"{len(now) - len(todo)} unchanged, {len(todo)} to check", flush=True)
    bad = 0
    with ProcessPoolExecutor(max(1, min(jobs, len(todo))), max_tasks_per_child=1) as pool:
        for w, j in [(w, pool.submit(run, w)) for w in todo]:
            found, sec = j.result()
            n, was = count(found), known.get(w)
            for c in CHECKS:
                if was and c not in was:                                       # a check that is newer than the list
                    continue
                most = was[c] if was else 0
                if n[c] <= most + (max(1, most // 20) if was else 0) or not was and lower:          # one more or less can be the processor's rounding
                    continue
                bad += 1
                print(f"{w}: {c} finds {n[c]}, {most} allowed" + ("" if was else ". New here: fix them, or add it to known.json with --lower"))
                f = FOUND / (w.replace(":", "_") + ".json")
                old = {(x["what"], x["part"], str([round(v, 1) for v in x["at"]])) for x in (json.loads(f.read_text()) if f.exists() else []) if x["check"] == c}
                for x in [x for x in found if x["check"] == c and (x["what"], x["part"], str([round(v, 1) for v in x["at"]])) not in old][:12]:
                    print("    new:", x["what"], x["part"], "at", x["at"])
            print(f"{w}: " + ", ".join(f"{k} {v}" for k, v in n.items()) + f" ({sec} s)", flush=True)
            if lower:
                known[w] = {c: min(n[c], was.get(c, n[c])) if was else n[c] for c in CHECKS} | {"files": now[w]}
                keep(FOUND, w, found, CHECKS)
    if lower:
        KNOWN.write_text("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(known[k])}" for k in sorted(known) if k in now) + "\n}\n")
    print("more finds than allowed" if bad else "no model has more finds than allowed")
    return int(bad > 0)


def keep(folder, what, found, only):
    f = folder / (what.replace(":", "_") + ".json")
    if f.exists():                                                             # keep what the checks not run now found before
        found = [x for x in json.loads(f.read_text()) if x["check"] not in only] + found
    f.write_text("[\n" + ",\n".join(json.dumps(x) for x in found) + "\n]\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="*")
    p.add_argument("--only", default=",".join(CHECKS))
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--most", type=int, default=30)
    p.add_argument("--out", type=Path)
    p.add_argument("--inside", help="another inside model for the ship, to compare")
    p.add_argument("--limit", action="store_true", help="check the models that changed, and fail if one has more finds than known.json allows")
    p.add_argument("--lower", action="store_true", help="with --limit: store the new, lower numbers")
    a = p.parse_args()
    if a.limit or not a.what:
        return limit(a.jobs, a.what == ["all"], a.lower)
    what = every() if a.what == ["all"] else a.what
    folder = a.out or (FOUND if a.what == ["all"] else None)
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
    only = a.only.split(",")
    with ProcessPoolExecutor(min(a.jobs, len(what)), max_tasks_per_child=1) as pool:
        jobs = {w: pool.submit(run, w, only, a.inside) for w in what}
        for w, j in jobs.items():
            found, sec = j.result()
            n = {c: sum(x["check"] == c for x in found) for c in only}
            print(f"{w}: " + ", ".join(f"{k} {v}" for k, v in n.items()) + f" ({sec} s)", flush=True)
            if folder:
                keep(folder, w, found, only)
            else:
                for c in only:
                    rows = [x for x in found if x["check"] == c]
                    for x in rows[:a.most]:
                        print("   ", c, x["what"], x["part"], "at", x["at"], {k: v for k, v in x.items() if k not in ("check", "what", "part", "at")})
                    if len(rows) > a.most:
                        print(f"    {c}: {len(rows) - a.most} more")


if __name__ == "__main__":
    sys.exit(main())
