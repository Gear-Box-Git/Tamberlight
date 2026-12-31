"""Props that ships share with stations and flats, so a mug or a jar is the same thing everywhere.

The models are made in art/places/kits/props.py and art/places/kit/borrow.py, with +Y up and the front to +Z.
Here they arrive in ship axes: standing on z = 0, front to -Y, in metres.

    borrow.prop("jar", "TEA")        borrow.boots()        borrow.garment("#4C5A66", "jacket")
"""
import functools
import os
import sys
import numpy as np
from .mesh import Mesh
from .mats import pal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)
GLOWS = {"lamp_red": "lightred", "lamp_green": "lightgreen", "lamp_amber": "lightamber", "lamp_warm": "lightwarm", "lamp_cool": "light"}


def _srgb(c):
    return np.clip(c, 0, 1)**(1/2.2)*255


def convert(m, swap=None, step=12):
    """A places Mesh as a ship Mesh. swap: {places material: ship material}. Colours are rounded to `step` of 255."""
    from art.places.kit.materials import MATERIALS
    out = Mesh()
    for mat, (p, n, uv, c, idx) in m.packed().items():
        look = MATERIALS[mat]
        p, n = np.c_[p[:, 0], -p[:, 2], p[:, 1]], np.c_[n[:, 0], -n[:, 2], n[:, 1]]
        # corners in one place with one normal become one corner, so round things shade round and edges stay crisp
        _, first, at = np.unique(np.round(np.c_[p/2e-5, n*16]).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        idx = np.array(idx)
        tri = at.ravel()[idx]
        flat = np.cross(p[idx[:, 1]]-p[idx[:, 0]], p[idx[:, 2]]-p[idx[:, 0]])      # some sheets there are wound the other way
        back = (flat*n[idx].sum(1)).sum(1) < 0
        tri[back], idx[back] = tri[back][:, ::-1], idx[back][:, ::-1]
        good = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 2] != tri[:, 0])
        tri, idx = tri[good], idx[good]
        base = len(out.v)
        out.v += [tuple(map(float, q)) for q in p[first]]
        name = (swap or {}).get(mat) or GLOWS.get(mat) or ("glassclear" if "alpha" in look else None)
        if name:
            names = [name]*len(tri)
        else:
            tint = (np.array([int(look["color"][i:i+2], 16) for i in (1, 3, 5)])/255)**2.2
            col = np.clip(np.round(_srgb(c[idx].mean(1)*tint)/step)*step, 0, 255).astype(int)
            names = [pal("#%02X%02X%02X" % tuple(q), look["rough"], look["metal"]) for q in col]
        out.f += [(tuple(int(base+k) for k in t), q, True, None) for t, q in zip(tri, names)]
    return out


def prop(name, *a, swap=None, step=12, scale=1.0, **k):
    """Anything in art/places/kits/props.py by name, with its own arguments."""
    from art.places.kit.mesh import Mesh as Places
    from art.places.kits import props
    m = Places()
    getattr(props, name)(m, (0, 0, 0), 0, *a, scale=scale, **k)
    out = convert(m, swap, step)
    if name == "pillow":                                 # its two faces are wound alike, so one always shows its back
        v, piece = np.asarray(out.v), out.pieces()
        k = np.bincount(piece).argmax()                  # the rest is the seam round the edge
        for i in np.flatnonzero(piece == k):
            q = v[list(out.f[i][0])]
            if np.cross(q[1]-q[0], q[2]-q[0])[2]*(q[:, 2].mean()-a[0][1]*scale/2) < 0:
                out.f[i] = (out.f[i][0][::-1], *out.f[i][1:])
    return out


@functools.lru_cache(None)
def _boots(dye):
    from art.places.kit import borrow
    m = convert(borrow.boots(1), step=24)
    if dye:
        want = np.array([int(dye[i:i+2], 16) for i in (1, 3, 5)], float)
        def dyed(mat):
            q = np.array([int(mat[5+i:7+i], 16) for i in (0, 2, 4)], float).mean()
            return pal("#%02X%02X%02X" % tuple(np.clip(np.round(want*(.35+q/90)/12)*12, 0, 255).astype(int)), .62)
        m.f = [(i, dyed(mat), s, u) for i, mat, s, u in m.f]
    return m.turned("z", 180)


def boots(dye=None):
    """A pair of work boots, toes to -Y."""
    return _boots(dye).at()


def garment(dye="#4C5A66", part="jacket", body="m", detail=2):
    """Work clothes hanging from the collar at z = 0, front to -Y."""
    from art.places.kit import borrow
    return convert(borrow.garment(body, dye, part, detail), step=16).turned("z", 180)
