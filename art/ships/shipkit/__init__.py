"""Ship kit: everything needed to build a Tamberlight ship from a script.

Axes while building: +X starboard, +Y towards the nose, +Z up, metres.
The exporter turns that into the game's +X right, +Y up, -Z forward.
"""
from .mesh import Mesh, T, rot, chain, detail, set_lod, set_round, fine, seg
from .loft import Hull, pchip
from .paint import Atlas
from .ship import Ship
from . import prims, parts, fittings, mats, rooms, guns, pressure_suit
