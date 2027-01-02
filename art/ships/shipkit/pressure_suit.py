"""Empty pressure suits for lockers and racks: the suit that people wear (client/assets/character/suit_dray_*), with nobody in it.

    m.join(suit("#C9A23A").at(x, y, z))            # stands on z = 0, faces -Y
    m.join(helmet().at(x, y, shelf))               # a helmet alone, on its neck ring

Folds, seams, straps and lettering come from the suit's own pictures, which the game puts on ("worn" in ship_model.gd).
Do not model a suit by hand: next to a person in the real one it looks like a toy.
"""
import functools
import json
import os
import struct

import numpy as np

from .mesh import Mesh
from .mats import rgb

PEOPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../client/assets/character")
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
KIND = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
SOFT = ("suit_pressure",)                                         # dyed in the cloth's colour
HARD = ("plates", "pack", "helmet")                               # painted in the plates' colour
VISOR = "pal:#0D1013:0.06:0.0"                                    # shut and dark: there is no head behind it
THIN = {"helmet": 1500, "plates": 2500, "ring_neck": 1300, "suit_pressure": 3300}        # triangles, for what is thinned out of the full suit
ARMS = .21                                                        # how far the hands stand out: clear of the plates on the thighs
DARK = "pal:#141414:0.95:0.0"


def worn(soft=None, hard=None):
    """Material of a piece of suit. None leaves it as the maker made it: grey cloth, white plates, green piping."""
    soft, hard = (c.split(":")[1] if c and c.startswith("pal:") else c for c in (soft, hard))
    return f"worn:{soft}:cloth" if soft else f"worn:{hard}:plate" if hard else "worn"


def tint(mat):
    """Corner colour for a "worn" material: the colour wanted, and in alpha what is dyed in it: 1 cloth, 0.5 plates, 0 nothing."""
    if mat == "worn":
        return (1.0, 1.0, 1.0, 0.0)
    _, colour, kind = mat.split(":")
    return (*rgb(colour).tolist(), 1.0 if kind == "cloth" else .5)


@functools.lru_cache(None)
def _load(body, level):
    """Surfaces of a suit as (node, material, points, uv, faces, bones, weights), its joints by name, and who hangs from whom."""
    b = open(os.path.join(PEOPLE, f"suit_dray_body_{body}{f'_lod{level}' if level else ''}.glb"), "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    g, blob = json.loads(b[20:20+n]), b[28+n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        t, k = np.dtype(KIND[a["componentType"]]), WIDTH[a["type"]]
        step, at = v.get("byteStride") or t.itemsize*k, v.get("byteOffset", 0)+a.get("byteOffset", 0)
        raw = np.frombuffer(blob, np.uint8)[at+np.arange(a["count"])[:, None]*step+np.arange(t.itemsize*k)]
        out = np.frombuffer(raw.tobytes(), t).reshape(-1, k)
        return out/np.iinfo(t).max if a.get("normalized") else out
    skin, up = g["skins"][0], {c: i for i, q in enumerate(g["nodes"]) for c in q.get("children", ())}
    names = [g["nodes"][i]["name"] for i in skin["joints"]]
    rest = np.linalg.inv(read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1))
    joints = {q: rest[k][:3, 3] for k, q in enumerate(names)}
    parent = {g["nodes"][i]["name"]: g["nodes"][up[i]]["name"] for i in skin["joints"] if up.get(i) in skin["joints"]}
    out = []
    for q in g["nodes"]:
        for p in g["meshes"][q["mesh"]]["primitives"] if "mesh" in q else ():
            a = p["attributes"]
            w = read(a["WEIGHTS_0"]).astype(float)
            out.append((q["name"], g["materials"][p["material"]]["name"], read(a["POSITION"]).astype(float), read(a["TEXCOORD_0"]).astype(float),
                        read(p["indices"]).reshape(-1, 3).astype(int), read(a["JOINTS_0"]).astype(int), w/w.sum(1, keepdims=True)))
    return out, names, joints, parent


def _aim(a, b):
    """Rotation that takes direction a to b."""
    a, b = np.asarray(a, float)/np.linalg.norm(a), np.asarray(b, float)/np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3)+k+k @ k/(1+c)


def _hung(names, J, parent, arms):
    """Each bone's turn and shift with the arms hanging and the legs straight. arms: how far the hands stand out."""
    turn = {}
    for s, e in (("l", -1), ("r", 1)):
        d = lambda a, b: J[f"{b}_{s}"]-J[f"{a}_{s}"]
        turn["upperarm_"+s] = _aim(d("upperarm", "lowerarm"), (e*arms, -1, .03))
        turn["lowerarm_"+s] = _aim(turn["upperarm_"+s] @ d("lowerarm", "hand"), (e*arms*.3, -1, -.16)) @ turn["upperarm_"+s]
        turn["thigh_"+s] = _aim(d("thigh", "calf"), (e*.045, -1, -.01))
        turn["calf_"+s] = _aim(turn["thigh_"+s] @ d("calf", "foot"), (e*.03, -1, .01)) @ turn["thigh_"+s]
        turn["foot_"+s] = _aim(d("foot", "ball")*(1, 0, 1), (e*.22, 0, -1))
    at, R = {}, {}

    def go(q):
        if q not in R:
            up = parent.get(q)
            if up:
                go(up)
            R[q] = turn.get(q, R[up] if up else np.eye(3))
            at[q] = at[up]+R[up] @ (J[q]-J[up]) if up else J[q]
        return R[q], at[q]-R[q] @ J[q]
    r = [go(q) for q in names]
    return np.stack([a for a, _ in r]), np.stack([b for _, b in r])


@functools.lru_cache(None)
def _posed(body, level, arms):
    out, names, J, parent = _load(body, level)
    R, S = _hung(names, J, parent, arms)
    made = []
    for node, mat, p, uv, f, j, w in out:
        q = np.einsum("nk,nkab,nb->na", w, R[j], p)+np.einsum("nk,nka->na", w, S[j])
        made.append((node, mat, np.column_stack([-q[:, 0], q[:, 2], q[:, 1]]), np.column_stack([uv[:, 0], 1-uv[:, 1]]), f))   # the game's axes to ours, facing -Y
    low = min(p[:, 2].min() for n, _, p, _, _ in made if n == "boots")
    return [(n, m, p-(0, 0, low), uv, f) for n, m, p, uv, f in made]


def _thin(piece, most):
    """A piece with at most about `most` triangles."""
    import meshoptimizer as mo
    n, mat, p, uv, f = piece
    out = np.zeros(f.size, np.uint32)
    k = mo.simplify(out, f.ravel().astype(np.uint32), p.astype(np.float32), target_index_count=int(most)*3, target_error=.02)
    return n, mat, p, uv, out[:k].reshape(-1, 3).astype(int)


@functools.lru_cache(None)
def _pieces(body="m", level=1, near=True):
    """The suit's pieces. Neck, helmet and chest are at eye height, and the simple ones have lost their folds and roundness:
    those are the full ones, thinned out."""
    full = {q[:2]: q for q in _posed(body, 0, ARMS)}
    return [full[q[:2]] if q[0] == "visor" else _thin(full[q[:2]], THIN[q[0]]) if q[0] in THIN and q[1] == "suit" and level and (near or q[0] == "ring_neck") else q for q in _posed(body, level, ARMS)]


def _ahead(p, f):
    """Which faces can be seen by somebody in front, nearly as far round as the sides."""
    n = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    return n[:, 1] < .3*np.linalg.norm(n, axis=1)


def _hole(p, f):
    """The edge of the smallest opening in a piece, in order round it, counter-clockwise from above."""
    _, first, at = np.unique(np.round(p, 5), axis=0, return_index=True, return_inverse=True)
    t, after = at.ravel()[f], {}
    sides = {(a, b) for q in t for a, b in zip(q, np.roll(q, -1)) if a != b}
    for a, b in sides:
        if (b, a) not in sides:
            after[a] = b
    best = None
    while after:
        a, b = after.popitem()
        loop = [a]
        while b in after:
            loop.append(b)
            b = after.pop(b)
        v = p[first[loop]]
        wide = np.ptp(v, axis=0).max()
        if len(loop) > 7 and b == a and wide > .06 and (best is None or wide < best[0]):
            best = wide, v
    v = best[1]
    x, y = (v-v.mean(0))[:, :2].T
    return v if (x*np.roll(y, -1)-y*np.roll(x, -1)).sum() > 0 else v[::-1]


def _put(m, pieces, soft, hard):
    for node, mat, p, uv, f in pieces:
        if mat == "suit_visor":
            look, uv = VISOR, None
        else:
            look = worn(soft if node in SOFT else None, hard if node in HARD else None)
        _, first, at = np.unique(np.round(p, 5), axis=0, return_index=True, return_inverse=True)   # joined up, so that it is shaded smooth over the pictures' seams
        t = at.ravel()[f]
        ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
        m.add(p[first], t[ok], look, None if uv is None else uv[f[ok]], smooth=True)
    return m


def suit(soft=None, hard=None, body="m", level=1, leave=(), near=True, wall=False):
    """A whole suit, standing on z = 0 and facing -Y as if on a stand. soft, hard: colours of cloth and plates.
    body: m is 1.84 m tall with its helmet, f 1.76, m2 1.83, f2 1.70. leave: pieces to leave out, such as "helmet" or "pack".
    About 15,000 triangles, or 13,000 with near=False, for a room with a whole row of them.
    wall: it stands with its back to a wall, so what only the wall sees is left out and the rest is simpler: about 7,500 triangles."""
    leave = set(leave) | ({"visor"} if "helmet" in leave else set())
    pieces = [q for q in _pieces(body, level, near) if q[0] not in leave]
    if wall:
        pieces = [(n, a, p, uv, f[_ahead(p, f)]) for n, a, p, uv, f in (_thin(q, len(q[4])*.78) if q[1] == "suit" and q[0] != "ring_neck" else q for q in pieces)]
    m = _put(Mesh(), pieces, soft, hard)
    if "helmet" in leave:                                        # look down the neck and there is dark, not the back of the chest
        hole = _hole(*next((q[2], q[4]) for q in _pieces(body, level, near) if q[0] == "ring_neck"))
        m.add(hole-(0, 0, .0015), [tuple(range(len(hole)))], DARK)
    return m


def neck(body="m"):
    """Height of the neck ring's top on suit(), for hangers and shelves."""
    return next(q[2] for q in _pieces(body) if q[0] == "ring_neck")[:, 2].max()


def helmet(hard=None, level=1):
    """A helmet standing on z = 0, visor to -Y, 0.34 m wide and 0.36 m high."""
    pieces = [q for q in _pieces("m", level) if q[0] in ("helmet", "visor")]
    p = np.vstack([q[2] for q in pieces])
    lo, hi = p.min(0), p.max(0)
    m = _put(Mesh(), [(n, a, q-((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]), uv, f) for n, a, q, uv, f in pieces], None, hard)
    a = np.linspace(0, 2*np.pi, 24, endpoint=False)
    return m.add(np.column_stack([.10*np.cos(a), .10*np.sin(a), np.full(24, .05)]), [tuple(range(24))], DARK)


def boots():
    """The suit's boots side by side on z = 0, toes to -Y."""
    return _put(Mesh(), [q for q in _pieces() if q[0] == "boots"], None, None)
