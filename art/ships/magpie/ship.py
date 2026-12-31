"""Patchwork Union Magpie "Second Helping", 35 m salvager.

A riveted drum with a tug's wheelhouse on top, a site crane folded along its back, a wing from a Dray
on one side and one from an Ostrell on the other, a green tail and a single blue winglet.
Sizes, feet, lift engines and wing area follow data/ships/magpie.ron.
"""
from shipkit import Ship, guns
from .hull import GROUND, LENGTH, paint
from .inside import inside
from .outside import outside


def build():
    ship = Ship("magpie", "Patchwork Union", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, sh = paint()
    outside(ship, reg, sh)
    guns.turret(ship, "turret_1", (0, 3.4), "Pike Single", 6, "Patchwork")
    inside(ship, reg, sh)
    return ship
