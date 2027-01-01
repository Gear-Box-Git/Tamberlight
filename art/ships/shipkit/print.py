"""Printed paper for ships: notices, posters, instructions. The sheets come from art/print (see its README)."""
import math
import sys
from pathlib import Path

from .mesh import Mesh

_ROOT = str(Path(__file__).resolve().parents[3])
if _ROOT not in sys.path:
    sys.path.append(_ROOT)
from art.print import sheet as _sheet  # noqa: E402

size, paper_colour = _sheet.size, _sheet.paper_colour


def printed(name, sheet, **how):
    """One sheet of set `name`, centred, facing -Y with the wall at y = 0. `how` is explained in art/print/sheet.py."""
    m = Mesh()
    for p in _sheet.build(name, sheet, **how):
        m.add([(x, -z, y) for x, y, z in p.v], p.f, p.material, [(u, 1 - v) for u, v in p.uv], smooth=True)
    return m


def spine(name, sheet, w, h):
    """The printed spine of a book, w by h, facing -Y on y = 0, standing on z = 0."""
    u0, v0, u1, v1 = _sheet.load(name)["sheets"][sheet]["uv"]
    return Mesh().add([(-w/2, 0, 0), (w/2, 0, 0), (w/2, 0, h), (-w/2, 0, h)], [(0, 1, 2, 3)], f"print_{name}",
                      [(u0, 1-v1), (u1, 1-v1), (u1, 1-v0), (u0, 1-v0)])


def round_label(name, sheet, r, z0, seg=10):
    """One sheet stuck round an upright bottle of radius r, facing -Y, its foot at z0. Give r a little more than the bottle's own."""
    u0, v0, u1, v1 = _sheet.load(name)["sheets"][sheet]["uv"]
    w, h = size(name, sheet)
    v, uv = [], []
    for k in range(seg+1):
        a = w/r*(k/seg-.5)
        for z, q in ((z0, v1), (z0+h, v0)):
            v.append((r*math.sin(a), -r*math.cos(a), z))
            uv.append((u0+(u1-u0)*k/seg, 1-q))
    return Mesh().add(v, [(2*k, 2*k+2, 2*k+3, 2*k+1) for k in range(seg)], f"print_{name}", uv, smooth=True)
