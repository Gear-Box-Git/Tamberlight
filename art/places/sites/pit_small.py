"""Small bay with a sliding roof, for ports on the ground: takes ships up to 24 x 17 x 6 m. Shared shapes: kits/bays.py."""
from ..kits import bays

SIZE = bays.Size("pit_small", x=13.3, z=16.5, h=10.1, per_end=3, seconds=10.0)


def build():
    return bays.build(SIZE)
