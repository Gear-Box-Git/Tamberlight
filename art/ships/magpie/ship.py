"""Patchwork Union Magpie "Second Helping", 35 m salvager.

A riveted drum with a tug's wheelhouse on top, a site crane folded along its back, a wing from a Dray
on one side and one from an Ostrell on the other, a green tail and a single blue winglet.
Sizes, feet, lift engines and wing area follow data/ships/magpie.ron.
"""
from shipkit import guns, prims as P, Ship, set_round
from shipkit.mats import DARK
from stray.patchwork import lean
from .hull import GROUND, LENGTH, paint
from .inside import inside
from .outside import outside


def build():
    set_round(.6)
    ship = Ship("magpie", "Patchwork Union", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, hull, sh, skin = paint()
    lean(True)
    outside(ship, hull, sh, skin)
    inside(ship, sh)
    ship.outside.join(P.box(1.1, 1.6, .16, DARK, 0, (0, -2.55, -3.08)))
    guns.turret(ship, "turret_1", (0, -2.55), "Pike Single", 6, "Patchwork", "down")      # the boom lies along the roof
    return ship
