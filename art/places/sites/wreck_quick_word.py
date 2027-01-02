"""The Relay Quick Word, on Oru. A courier who flew under a storm to save four minutes."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_quick_word", "relay", "oru", turn=(160, -3, 14), seed=7,
              bites=[(2.1, 0.5, 0.8, 1.5), (0.0, 0.3, -9.6, 1.5), (-1.0, 1.4, 6.2, 1.3), (-3.6, -0.3, 5.0, 1.2)],
              lost={"rudder": (-6.5, 0.0, -13.0, 15, 0, 85), "flap_left": (9.5, 0.1, 2.0, 80, 4, 3), "flap_right_tip": None})
    w.heap(0.5, 10.5, 12, 13, 1.7, 10)
    w.heap(5.0, -2.0, 9, 17, 1.1, 165)
    w.scatter(10, (-2, 0), 15, size=(0.4, 1.6), color=0.95, mat="hull_white")
    return w.log().finds((-5.0, -1.5), (-6.5, 2.5)).arrive(-14, 8, -50).done()
