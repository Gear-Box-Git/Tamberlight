"""Fewer draws for a kit of furnished pieces. Every material in a piece is a draw of its own each time the piece is seen,
and most of them cover a knob or a strap. fewer(KIT, 345) paints the smallest of those patches on to the plain
paint, plastic or steel that a piece can share, in the colour they had, until the whole kit has at most that many."""
import numpy as np

from .materials import MATERIALS
from .mesh import _rgb


def _area(ps):
    a = 0.0
    for p, _, _, _, i in ps:
        if len(i):
            a += np.linalg.norm(np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]]), axis=1).sum() / 2
    return a


def _plain(name):
    """The untextured material that can stand for this one, or None if it glows, is clear, cut out or seen from both sides."""
    s = MATERIALS.get(name)
    if s is None or s["emit"] or any(s.get(k) for k in ("alpha", "cut", "double", "maps")) or name in ("plastic", "enamel", "steel_satin"):
        return None
    return "steel_satin" if s["metal"] >= 0.5 else "enamel" if s["rough"] < 0.35 else "plastic"


def fewer(kit, most, biggest=0.6):
    """Never touches a patch of more than `biggest` square metres."""
    count = sum(len(m.parts) for m in kit.pieces.values())
    rows = sorted((_area(ps), n, mat) for n, m in kit.pieces.items() for mat, ps in m.parts.items() if _plain(mat))
    for area, n, mat in rows:
        if count <= most or area > biggest:
            break
        parts, to = kit.pieces[n].parts, _plain(mat)
        k = np.minimum(_rgb(MATERIALS[mat]["color"]) / _rgb(MATERIALS[to]["color"]), 1.0)
        count -= to in parts
        parts.setdefault(to, []).extend((p, nn, uv, c * k, i) for p, nn, uv, c, i in parts.pop(mat))
    return count
