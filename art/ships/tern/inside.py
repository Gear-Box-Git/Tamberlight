"""Tern inside: two decks from the engineer's bay to the cockpit door. Rooms are in inside_upper.py and
inside_lower.py, furniture and props in inside_parts.py. Forward of the cockpit door belongs to cockpit.py."""
from shipkit.mesh import detail
from . import inside_lower, inside_upper
from .inside_parts import Kit


def add(ship):
    if detail():                                         # the inside is only ever exported at full detail
        return
    k = Kit(ship)
    inside_lower.add(k)
    inside_upper.add(k)
