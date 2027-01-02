"""The Mastiff Even Money, on Hale. She won the fight and lost her engines."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_even_money", "mastiff", "hale", turn=(40, -3.5, 8), seed=23,
              bites=[(-3.0, 0.6, 7.0, 2.2), (-2.6, -1.0, 9.0, 1.6), (1.5, 2.6, 11.5, 1.7), (3.3, 0.8, -3.2, 1.3), (-1.5, 3.0, -13.0, 0.9)],
              lost={"tail_left": (-12.0, 0.2, 9.5, 15, 4, 78), "block_rear_left": (-10.5, 0.3, -2.0, 60, 7, 12), "plate_back": (11.0, 0.1, 8.5, -30, 4, 5), "gun_right": None})
    w.heap(-6.0, -12.5, 17, 12, 1.5, 40)
    w.heap(7.0, 2.5, 9, 18, 1.0, 40)
    w.scatter(16, (0, 2), 19, size=(0.5, 2.2), mat="hull_dark", color=0.8)
    return w.log().finds((-9.0, 4.0), (-11.0, 6.0), (8.5, -7.5)).arrive(-18, -3, -95).done()
