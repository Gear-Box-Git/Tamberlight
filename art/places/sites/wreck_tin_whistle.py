"""The Stoat Tin Whistle, adrift near the Patience. One of two that went to look at the lights."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_tin_whistle", "stoat_crew", turn=(-50, -20, 65), seed=43,
              bites=[(1.9, 0.2, 3.5, 1.5), (-1.0, 1.0, 6.5, 1.4), (-1.3, 0.3, -3.0, 0.9)],
              lost={"wing_right": (9.0, -3.5, 7.0, 40, 60, 20), "plate_nose": None, "tail_left": (-7.0, 4.0, 13.0, 10, 20, 100)})
    w.scatter(14, (3, 2), 17, size=(0.3, 1.6), mat="hull_dark", color=0.9, clear=6)
    return w.log().finds((0.4, -0.4, 2.5), (-0.6, 0.1, 5.0)).arrive(13, -10, 125).done()
