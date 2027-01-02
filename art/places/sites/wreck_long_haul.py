"""The Drudge Long Haul, on Sill. Nose down in the ice with her ore still in her."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_long_haul", "drudge", "sill", turn=(-150, -5, -1), seed=19,
              bites=[(3.3, -3.4, 5.0, 2.1), (3.6, -1.6, 7.2, 1.5), (-1.5, 1.8, 3.0, 1.8), (-3.3, -4.1, -10.0, 1.9)],
              lost={"arm_fore": (-9.0, 0.3, 6.0, 65, 5, 8), "panel_front_right": None, "panel_rear_left": (11.0, 0.1, -9.0, -25, 3, 5)})
    w.heap(6.5, 9.0, 18, 14, 2.9, 30)
    w.heap(-7.0, 5.5, 12, 20, 1.9, 25)
    w.heap(1.0, -13.5, 20, 11, 1.5, 10)
    w.heap(-6.5, -11.5, 13, 15, 2.5, 30)
    w.scatter(12, (-3, -3), 18, size=(0.6, 2.4), mat="plate_rust", color=0.8)
    return w.log().finds((-9.0, -6.5), inside=3).arrive(-18, -14, -130).done()
