"""Dray & Sons Tern, 40 m. Outside, rooms and cockpit are separate files that share dims.py."""
from shipkit import Ship, set_round
from . import cockpit, dims, inside, outside


def build():
    set_round(.45)                                            # or she runs out of triangles outside
    ship = Ship("tern", "Dray & Sons", dims.LENGTH, dims.GROUND, flies=("wings", "vtol"))
    outside.add(ship)
    inside.add(ship)
    cockpit.add(ship)
    return ship
