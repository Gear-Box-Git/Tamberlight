"""The Fry Small Change, adrift over Ondra's clouds. A student counting storms, with a tank that had been counted wrong."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_small_change", "fry", turn=(65, 18, 25), seed=61,
              bites=[(-1.1, 0.5, 2.8, 1.0), (0.4, 1.3, -2.0, 0.8)],
              lost={"rudder_left": None, "panel_right_3": (4.5, 2.0, 3.0, 20, 40, 60)})
    w.scatter(6, (0, 0), 11, size=(0.25, 1.0), mat="ceramic_bone", color=0.95, clear=5)
    return w.log().finds((0.3, 0.0, -1.5)).arrive(-8, -9, -140).done()
