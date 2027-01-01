"""A small mesh accumulator. Pure numpy, no Blender needed."""
import math
import numpy as np

_LOD = 0


def set_lod(n):
    global _LOD
    _LOD = n


def detail():
    """0 is the full model, 1 is for a few hundred metres off, 2 is for far away."""
    return _LOD


def fine():
    """True only while building the full model. Guard small parts with this."""
    return _LOD == 0


def seg(n, least=6):
    """Segments for a round thing, fewer at lower detail."""
    return max(least, int(round(n / (1, 2, 4)[_LOD])))


ROUND = 1.0


def set_round(k):
    """How round round things are: 1 for most ships, down to 0.6 for one so full of pipes and rails that it runs out of
    triangles. Set it at the top of build()."""
    global ROUND
    ROUND = k


def round_seg(n, r, arc=360):
    """Sides for a round thing of radius r. On the full model enough of them that the outline bends by under a millimetre,
    so nobody sees flat edges at arm's length. Fewer than 8 is taken as meant: bolts and square bars."""
    if _LOD == 0 and n >= 8 and r > .012:
        n = max(n, math.ceil(min(64, max(10, 75*math.sqrt(r)))*ROUND*arc/360))
    return seg(n, 6)


# ---- transforms: 4x4 numpy, column vectors ----
def T(x=0, y=0, z=0):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def rot(axis, deg):
    a = math.radians(deg)
    if isinstance(axis, str):
        axis = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    m = np.eye(4)
    m[:3, :3] = [[t*x*x+c, t*x*y-s*z, t*x*z+s*y],
                 [t*x*y+s*z, t*y*y+c, t*y*z-s*x],
                 [t*x*z-s*y, t*y*z+s*x, t*z*z+c]]
    return m


def chain(*ms):
    out = np.eye(4)
    for m in ms:
        out = out @ m
    return out


class Mesh:
    """Vertices plus faces. Each face is (indices, material, smooth, uvs or None).

    Faces without uvs are box-mapped in metres when the ship is exported, so tiling
    materials always come out at the right scale. Winding is counter-clockwise from outside.
    """

    def __init__(self):
        self.v = []
        self.f = []

    def add(self, verts, faces, mat, uvs=None, smooth=False):
        """uvs: one list per face, or one uv per vertex (same length as verts)."""
        base = len(self.v)
        verts = [tuple(map(float, p)) for p in verts]
        self.v.extend(verts)
        per_vert = uvs is not None and len(uvs) == len(verts) and np.ndim(uvs[0]) == 1
        for i, face in enumerate(faces):
            if uvs is None:
                uv = None
            elif per_vert:
                uv = [tuple(uvs[k]) for k in face]
            else:
                uv = [tuple(q) for q in uvs[i]]
            self.f.append((tuple(base + k for k in face), mat, smooth, uv))
        return self

    def join(self, other, m=None):
        if other is None:
            return self
        o = other if m is None else other.moved(m)
        base = len(self.v)
        self.v.extend(o.v)
        self.f.extend((tuple(base + k for k in idx), mat, sm, uv) for idx, mat, sm, uv in o.f)
        return self

    def moved(self, m):
        out = Mesh()
        if self.v:
            p = np.c_[np.asarray(self.v), np.ones(len(self.v))] @ np.asarray(m).T
            out.v = [tuple(q) for q in p[:, :3]]
        flip = np.linalg.det(np.asarray(m)[:3, :3]) < 0
        out.f = [((idx[::-1], mat, sm, uv[::-1] if uv else None) if flip else (idx, mat, sm, uv))
                 for idx, mat, sm, uv in self.f]
        return out

    def at(self, x=0, y=0, z=0):
        return self.moved(T(x, y, z))

    def turned(self, axis, deg):
        return self.moved(rot(axis, deg))

    def mirrored(self):
        """Port copy of a starboard part (flips X)."""
        return self.moved(np.diag([-1.0, 1, 1, 1]))

    def flipped(self):
        out = Mesh()
        out.v = list(self.v)
        out.f = [(idx[::-1], mat, sm, uv[::-1] if uv else None) for idx, mat, sm, uv in self.f]
        return out

    def recolour(self, mat):
        self.f = [(i, mat, s, u) for i, _, s, u in self.f]
        return self

    def pieces(self):
        """Which loose piece each face belongs to, as numbers. Corners in the same place join faces."""
        _, at = np.unique(np.round(np.asarray(self.v), 4), axis=0, return_inverse=True)
        at = at.ravel()
        up = list(range(int(at.max())+1))
        def top(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i
        for idx, *_ in self.f:
            a = top(at[idx[0]])
            for k in idx[1:]:
                up[top(at[k])] = a
        return np.array([top(at[idx[0]]) for idx, *_ in self.f])

    def tris(self):
        return sum(len(i) - 2 for i, *_ in self.f)

    def bounds(self):
        a = np.asarray(self.v)
        return a.min(0), a.max(0)
