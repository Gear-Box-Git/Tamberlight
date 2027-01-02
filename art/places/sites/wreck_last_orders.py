"""The Evensong Last Orders, on Hale. A yacht that went looking for somewhere quiet."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_last_orders", "evensong", "hale", turn=(-95, -2, -7), seed=31,
              bites=[(-3.3, 1.4, -6.5, 1.9), (-3.2, 0.4, -4.6, 1.4), (1.5, 2.9, 3.5, 1.8), (3.0, -1.2, 7.5, 1.5)],
              lost={"rudder_fin_left_1": (-13.0, 0.0, 9.0, 20, 0, 84), "flap_left_2": (4.0, 0.1, 12.0, 70, 4, 3), "panel_right_2": None})
    w.heap(14.0, 1.5, 14, 14, 1.9, 0)
    w.heap(-4.0, -5.5, 22, 9, 1.1, -4)
    w.scatter(11, (0, 4), 18, size=(0.4, 1.8), mat="white", color=0.9)
    return w.log().finds((5.0, 7.0), (7.5, 8.5), (2.0, 8.0)).arrive(12, 15, 50).done()
