"""Printed paper for ships: notices, posters, instructions. The sheets come from art/print (see its README)."""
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
