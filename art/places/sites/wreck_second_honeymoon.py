"""The Meridian Second Honeymoon, adrift off Stackhouse. Her passengers left in the boats. Her kitchen did not."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_second_honeymoon", "meridian", turn=(20, 12, 28), seed=41,
              bites=[(5.6, 0.6, 2.0, 2.8), (5.2, -1.6, 4.6, 2.2), (-4.0, 1.8, -12.0, 2.2), (0.5, -3.6, 18.0, 2.4), (-2.5, 1.9, 18.5, 1.8)],
              lost={"flap_right": None, "rudder_left": (-12.0, 9.0, 34.0, 50, 30, 60), "panel_right_2": (16.0, -3.0, 8.0, 20, 50, 10)})
    w.scatter(22, (8, 2), 30, size=(0.6, 2.6), mat="hull_white", color=0.95, clear=9)
    return w.log().finds((1.5, -2.6, 1.0), (-2.0, -2.3, 5.0), (2.5, -2.0, 9.0), (-1.0, -2.7, -4.0)).arrive(22, -30, 145).done()
