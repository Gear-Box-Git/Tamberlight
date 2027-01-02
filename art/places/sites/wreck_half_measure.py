"""The Wren Half Measure, on Hale. Her pilot walked away, and the boot prints only go one way."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_half_measure", "wren", "hale", turn=(140, -2, -9), seed=37,
              bites=[(1.4, 0.3, 0.9, 1.0), (-0.6, 0.9, 3.4, 0.9)],
              lost={"rudder_left": (4.5, 0.0, -5.5, 35, 0, 84), "wingtip_right": (-6.5, 0.1, 1.5, 80, 5, 4)})
    w.heap(-2.5, 4.0, 9, 7, 1.1, -40)
    w.scatter(5, (0, 0), 9, size=(0.3, 1.0), mat="hull_white", color=0.85, clear=3)
    return w.log().finds((-5.0, -2.0), (-4.0, -4.0)).arrive(-9, -8, -130).done()
