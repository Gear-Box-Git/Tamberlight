"""The Drudge Heavy Heart, adrift in the Grindstone. A rock went in at one side and out at the other."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_heavy_heart", "drudge", turn=(35, -14, 50), seed=67,
              bites=[(3.0, -3.4, 4.0, 2.5), (-3.0, -3.9, 6.5, 2.9), (0.0, -3.6, 5.2, 1.5), (-2.5, 1.5, 0.5, 1.6)],
              lost={"arm_fore": (10.0, 4.0, -9.0, 30, 60, 10), "arm_boom": None, "panel_rear_right": (9.0, -6.0, 9.0, 70, 20, 40)})
    w.scatter(18, (0, 5), 21, size=(0.5, 2.4), mat="plate_rust", color=0.85, clear=8)
    return w.log().finds((1.5, -4.2, -2.0), (-1.2, -3.8, -4.5), (0.5, -3.4, -6.0), (0.3, -4.3, 12.0)).arrive(19, -14, 125).done()
