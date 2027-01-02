"""Dray & Sons Tern, 40 m. Outside, rooms and cockpit are separate files that share dims.py."""
from unittest.mock import patch

from shipkit import Ship, fittings, set_round
from . import cockpit, dims, inside, outside


def build():
    set_round(.35)                                            # or she runs out of triangles outside
    ship = Ship("tern", "Dray & Sons", dims.LENGTH, dims.GROUND, flies=("wings", "vtol"))
    outside.add(ship)
    # nine doors can be in one view from the lobby, so the handles inside have no bolted feet either
    with patch.object(fittings, "handle", outside.grip):
        inside.add(ship)
    cockpit.add(ship)
    return ship
