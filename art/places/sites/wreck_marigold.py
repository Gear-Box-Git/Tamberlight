"""The Tern Marigold, on Oru. A storm put her down with a hold full of seed, and sand has come in at the ramp since."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_marigold", "tern", "oru", turn=(12, -2.5, 9), seed=3,
              bites=[(2.6, 0.2, -6.5, 1.8), (3.0, -0.6, -4.9, 1.2), (-1.2, 2.6, 7.5, 1.7), (3.6, -1.0, 12.0, 1.6), (0.0, 0.4, -20.4, 1.4)],
              lost={"flap_left_out": (-9.5, 0.1, 10.0, 70, 6, 4), "flap_right_out": None, "rudder_left": (8.5, 0.0, 21.0, -35, 2, 86), "panel_nose": None})
    w.heap(-5.5, -6.0, 13, 24, 1.5, 12)
    w.heap(3.5, -20.0, 17, 12, 2.0, -10)
    w.heap(6.5, 9.0, 13, 20, 1.3, 20)
    w.scatter(9, (3, -2), 17)
    return w.log().finds((8.5, -3.5), (9.5, -1.0), (-9.0, -12.5)).arrive(16, -14, 135).done()
