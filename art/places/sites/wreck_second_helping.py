"""The Magpie Second Helping, on Oru. She came down tail first after taking on more than she could lift."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_second_helping", "magpie", "oru", turn=(-35, 4, -7), seed=5,
              bites=[(-2.7, 0.2, 3.5, 1.9), (-2.4, 1.0, 5.6, 1.5), (0.5, 2.0, 11.5, 1.8), (2.5, -0.4, -2.5, 1.1)],
              lost={"rudder_main": (-8.0, 0.0, 15.5, 40, 0, 84), "crane_grab": (7.5, 0.2, -3.0, 20, 4, 8), "flap_left_out": None, "panel_right": (9.5, 0.0, 6.0, 110, 3, -6)})
    w.heap(3.0, 11.0, 16, 13, 2.0, -30)
    w.heap(-5.5, -6.0, 9, 17, 1.2, -35)
    w.scatter(11, (-4, 4), 17, color=(0.62, 0.5, 0.36))
    return w.log().finds((-8.5, 1.0), (-9.5, 4.5), (-6.5, 8.5)).arrive(-17, -6, -110).done()
