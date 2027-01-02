"""The Stoat Tin Drum, adrift near the Patience. The other one."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_tin_drum", "stoat", turn=(110, 35, -20), seed=47,
              bites=[(-1.3, 0.3, 2.0, 1.3), (0.5, 1.1, 4.4, 1.2)],
              lost={"wing_left": (-6.5, 2.5, 4.0, 70, 40, 30), "rudder_right": None, "plate_back": (4.0, 4.5, 1.0, 20, 60, 10)})
    w.scatter(11, (0, 1), 13, size=(0.3, 1.3), mat="hull_dark", color=0.9, clear=5)
    return w.log().finds((0.3, -0.2, 2.2)).arrive(-9, -9, -135).done()
