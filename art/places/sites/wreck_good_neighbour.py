"""The Stray Good Neighbour, on Hale. A shed with engines, and both of them stopped."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_good_neighbour", "stray", "hale", turn=(-20, 3, 12), seed=29, gear=False,
              bites=[(-1.3, 0.4, -1.4, 0.9), (0.4, 1.2, 2.4, 0.8)],
              lost={"push_plate": (-4.5, 0.1, -5.0, 30, 82, 0), "crane": None})
    w.heap(-2.5, 3.0, 8, 7, 0.9, -20)
    w.scatter(6, (0, 0), 9, size=(0.3, 1.1), color=(0.55, 0.5, 0.42), clear=3)
    return w.log().finds((3.5, -2.5), (4.5, 0.5)).arrive(8, -6, 130).done()
