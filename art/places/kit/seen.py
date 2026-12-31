"""Leaves out what nobody can see: the backs, undersides and insides of goods packed on a shelf."""
import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh

from .materials import MATERIALS

CLEAR = {n for n, m in MATERIALS.items() if "alpha" in m or m.get("cut")}
BOTH = {n for n, m in MATERIALS.items() if m.get("double") or m.get("cut")}
SPOTS = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)], float)
SPOTS /= SPOTS.sum(1, keepdims=True)


def outside_shop(w):
    """Where eyes can be in front of a shop `w` wide whose inside is solid: crouched to jumping, near and far."""
    x = np.linspace(-w / 2 - 3, w / 2 + 3, 11)
    return np.array([(a, y, z) for z in (0.35, 1.0, 3.0) for y in (0.7, 1.6, 2.4) for a in x])


def keep_seen(m, eyes, walls=None, only=None, near=99.0):
    """Drops every triangle of `m` that is turned away from or hidden from all `eyes`. `walls` also hide things.
    `only` names the one material to thin out, for goods in a crate whose own shadow should stay whole. Eyes further than `near` from a
    triangle are not tried on it."""
    ref = [(k, i) for k, ps in m.parts.items() for i in range(len(ps))]
    tris = [m.parts[k][i][0][m.parts[k][i][4]] for k, i in ref]
    t = np.concatenate(tris)
    out = np.concatenate([m.parts[k][i][1][m.parts[k][i][4]].sum(1) for k, i in ref])
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n = np.where((n * out).sum(1, keepdims=True) < 0, -n, n)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    both = np.concatenate([np.full(len(q), k in BOTH) for (k, _), q in zip(ref, tris)])
    solid = [q for (k, _), q in zip(ref, tris) if k not in CLEAR]
    if walls is not None:
        solid += [p[i] for k, ps in walls.parts.items() if k not in CLEAR for p, _, _, _, i in ps]
    scene = rtcore_scene.EmbreeScene()
    TriangleMesh(scene, np.concatenate(solid).astype(np.float32))
    seen = np.concatenate([np.full(len(q), only not in (None, k)) for (k, _), q in zip(ref, tris)])
    eyes = np.random.default_rng(1).permutation(eyes)  # far apart first: most is found early
    for k, spot in enumerate(SPOTS):
        at = np.einsum("tvi,v->ti", t, spot)
        for e in eyes if k == 0 else eyes[k::4]:  # the middle from everywhere, each corner from a quarter
            j = np.nonzero(~seen)[0]
            d = e - at[j]
            side = (d * n[j]).sum(1)
            j, d, side = (a[((side > 0) | both[j]) & ((d ** 2).sum(1) < near ** 2)] for a in (j, d, side))
            if not len(j):
                continue
            o = at[j] + n[j] * np.sign(side)[:, None] * 0.0015
            d = e - o
            r = scene.run(o.astype(np.float32), d.astype(np.float32), output=True)
            seen[j[(r["primID"] < 0) | (r["tfar"] >= 1)]] = True
    a = 0
    for (k, i), q in zip(ref, tris):
        if only not in (None, k):
            a += len(q)
            continue
        p, nn, uv, c, idx = m.parts[k][i]
        idx, a = idx[seen[a:a + len(q)]], a + len(q)
        used, new = np.unique(idx, return_inverse=True)
        m.parts[k][i] = (p[used], nn[used], uv[used], c[used], new.reshape(-1, 3))
    for k in list(m.parts):
        m.parts[k] = [x for x in m.parts[k] if len(x[4])]
        if not m.parts[k]:
            del m.parts[k]
    return m
