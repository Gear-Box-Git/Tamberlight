"""Dray & Sons Tern, 40 m. Outside, rooms and cockpit are separate files that share dims.py."""
from unittest.mock import patch

from shipkit import Ship, fittings, set_round
from . import cockpit, dims, fits, inside, outside


def build(fit=""):
    """fit: what the yard bolted on, from fits.py. The ships tern_cargo, tern_medical and tern_escort are this with one."""
    fits.use(fit)
    set_round(.24 if fit else .35)                                            # or she runs out of triangles outside
    ship = Ship("tern"+(fit and "_"+fit), "Dray & Sons", dims.LENGTH, dims.GROUND, flies=("wings", "vtol"))
    outside.add(ship)
    # nine doors can be in one view from the lobby, so the handles inside have no bolted feet either
    with patch.object(fittings, "handle", outside.grip):
        inside.add(ship)
    cockpit.add(ship)
    fits.far(ship)
    return ship
