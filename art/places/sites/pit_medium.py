"""Medium bay with a sliding roof, for ports on the ground: takes ships up to 55 x 40 x 12 m. Shared shapes: kits/bays.py."""
from ..kits import bays

SIZE = bays.Size("pit_medium", x=23.3, z=31.3, h=16.1, per_end=5, seconds=16.0)


def build():
    return bays.build(SIZE)
