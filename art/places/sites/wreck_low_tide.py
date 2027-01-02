"""The Conger Low Tide, on Oru. Surveyors who set down for a night beside a dune, and the dune moved."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_low_tide", "conger", "oru", turn=(75, 1.5, -5), seed=9,
              bites=[(0.5, 2.2, 3.0, 1.7), (-3.9, 0.2, -1.5, 1.2)],
              lost={"rudder_right": None, "panel_left_4": (-7.5, 0.1, 6.5, 30, 3, 5)})
    w.heap(-3.0, 5.5, 26, 13, 2.6, -8)
    w.heap(7.5, 2.5, 13, 15, 2.1, 30)
    w.heap(-10.0, -1.0, 11, 10, 1.1, 50)
    w.scatter(5, (0, -6), 14, size=(0.4, 1.3), mat="ceramic_bone", color=0.9)
    return w.log().finds((4.5, -7.5), (2.0, -9.0), (-4.5, -8.5)).arrive(8, -15, 150).done()
