"""Tern inside: two decks from the engineer's bay to the cockpit door. Rooms are in inside_upper.py and
inside_lower.py, furniture and props in inside_parts.py. Forward of the cockpit door belongs to cockpit.py."""
from shipkit.mesh import detail
from . import fits, inside_lower, inside_upper
from .inside_parts import Kit


def add(ship):
    if detail():                                         # the inside is only ever exported at full detail
        return
    before = len(ship.parts)                             # parts the outside made are not ours to touch
    k = Kit(ship)
    inside_lower.add(k)
    inside_upper.add(k)
    fits.inside(k)
    for p in ship.parts[before:]:                         # handles must pass inside the wall as a door slides
        if p.where == "inside" and p.name.startswith("door_") and p.name != "door_cubicle":
            p.v = [(x, max(-.046, min(.046, y)), z) for x, y, z in p.v]
        elif p.name == "door_cubicle":
            p.v = [(max(-.036, min(.036, x)), y, z) for x, y, z in p.v]
