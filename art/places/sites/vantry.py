"""Vantry around the main pad. Each part is built in its own module under art/places/vantry.

Frame: origin at the centre of the pad surface, +Z north, -X east (the drop), +X the canyon wall.
Set VANTRY_PARTS=street,port to build only some parts while working.
"""
import importlib
import os

from ..kit.place import Place
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION

PARTS = ["port", "street", "cutting", "bays", "canyon"]


def build():
    p = Place("vantry", [STATION, SCREENS])
    for n in os.environ.get("VANTRY_PARTS", ",".join(PARTS)).split(","):
        importlib.import_module(f"art.places.vantry.{n}").add(p)
    return p
