"""The Magpie Finders, adrift in the Grindstone. She was taking a wreck apart. It was not quite dead."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_finders", "magpie", turn=(-70, 25, -15), seed=71,
              bites=[(0.0, -0.4, -14.6, 2.3), (2.2, 0.0, -12.0, 1.5), (-2.4, 0.6, 1.5, 1.4)],
              lost={"crane": (8.0, 6.0, -10.0, 40, 30, 70), "crane_grab": None, "bay_top_left": (-7.0, 7.0, 4.0, 10, 50, 30)})
    w.scatter(16, (0, -12), 17, size=(0.4, 2.0), mat="hull_grey", color=(0.62, 0.5, 0.36), clear=6)
    return w.log().finds((0.8, -0.6, 3.0), (-0.9, 0.2, 5.0), (0.2, -0.9, 6.5)).arrive(-14, -16, -140).done()
