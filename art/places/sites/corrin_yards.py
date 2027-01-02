"""Corrin Yards, the shipyard town on Hale. See yards/layout.py for the plan; each part is a module in art/places/yards."""
import importlib
import os

from ..kit.place import Place
from ..kits.concourse import KIT as CONCOURSE
from ..kits.harrow import KIT as HARROW
from ..kits.stackhouse import KIT as STACK
from ..kits.station import KIT as STATION
from ..kits.vantry import KIT as VANTRY

PARTS = ("port", "hall", "slips", "gate", "works", "homes", "committee", "office", "clinic", "shops", "market")


def build():
    """PARTS=slips,gate in the environment builds only those, to look at one while working on it."""
    p = Place("corrin_yards", [STATION, HARROW, CONCOURSE, STACK, VANTRY])
    for part in os.environ.get("PARTS", ",".join(PARTS)).split(","):
        importlib.import_module(f"..yards.{part}", __package__).add(p)
    return p
