"""The Linnet Glass Slipper, on Sill. Somebody took her out from a party, in evening clothes."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_glass_slipper", "linnet", "sill", turn=(100, -4, -16), seed=17,
              bites=[(0.9, 0.7, 2.6, 1.0), (0.0, 0.4, -6.4, 1.0)],
              lost={"rudder_fin_left_1": (5.0, 0.0, 4.5, 60, 0, 84), "flap_right_2": None})
    w.heap(-5.5, 1.0, 10, 9, 1.4, 90)
    w.heap(3.0, 2.8, 8, 6, 0.8, 110)
    w.scatter(6, (0, 0), 10, size=(0.3, 1.0), mat="white", color=0.95, clear=3)
    return w.log().finds((-3.0, -4.0), (1.0, -5.0)).arrive(4, -10, 160).done()
