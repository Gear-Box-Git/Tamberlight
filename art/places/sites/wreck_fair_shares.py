"""The Stray Fair Shares, adrift in the Grindstone. She was taking a wreck apart. It was not quite dead."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_fair_shares", "stray", turn=(-70, 25, -15), seed=71,
              bites=[(0.9, 0.2, -3.6, 1.5), (-1.3, 0.5, 1.9, 1.1)],
              lost={"push_plate": (3.5, 2.5, -7.5, 40, 30, 70), "crane": (-5.0, 3.5, 2.0, 10, 50, 30)})
    w.scatter(14, (0, -5), 12, size=(0.3, 1.5), mat="hull_grey", color=(0.62, 0.5, 0.36), clear=4)
    return w.log().finds(inside=2).arrive(-9, -10, -140).done()
