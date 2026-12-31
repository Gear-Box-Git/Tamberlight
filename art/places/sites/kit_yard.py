"""Test yard: every station piece in rows, to look at and to prove the pipeline."""
from ..kit.place import Place
from ..kits.station import KIT


def build():
    p = Place("kit_yard", [KIT])
    x = {"st": 0.0, "pr": 0.0, "ex": 0.0}
    z = {"st": -10.0, "pr": 0.0, "ex": -40.0}
    for n, m in KIT.pieces.items():
        k = n[:2]
        lo, hi = m.bounds()
        p.put(n, (x[k] - lo[0], -lo[1] if k == "ex" else 0, z[k]))
        x[k] += hi[0] - lo[0] + (4 if k == "ex" else 0.8)
    p.collide((400, 1, 120), (100, -0.5, -30))
    p.spawn("start", (0, 0, 6))
    p.view("props", (9, 3.2, 9), (9, 1, -2), 70)
    p.view("inside", (22, 5, 9), (22, 1.5, -10), 75)
    p.view("outside", (60, 34, 45), (70, 3, -40), 80)
    p.light((9, 8, 5), energy=3, reach=25, shadow=True)
    return p
