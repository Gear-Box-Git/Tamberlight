"""The Tern Plain Sailing, adrift on the way to the Gardens. Nothing hit her. Her cooler stopped, and then everything did."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_plain_sailing", "tern", turn=(-15, -10, -35), seed=59,
              bites=[(1.0, -2.0, 4.0, 1.7), (2.5, -0.6, 4.6, 1.5), (-2.0, 2.2, 5.0, 1.2)],
              lost={"rudder_right": None, "panel_heat_right_2": (7.5, -4.0, 8.0, 50, 30, 20)})
    w.scatter(8, (4, 4), 18, size=(0.4, 1.8), mat="hull_white", color=0.95, clear=7)
    return w.log().finds((0.5, -1.2, -3.0), (-0.9, -0.9, -6.0), (0.2, -0.7, 0.0)).arrive(15, -15, 135).done()
