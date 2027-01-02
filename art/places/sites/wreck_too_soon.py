"""The Arc 44 Too Soon, adrift off Corrin. She led the race for one gate longer than she should have."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_too_soon", "arc_44", turn=(15, 8, 140), seed=53,
              bites=[(1.2, 0.3, 2.8, 1.1), (-0.9, 0.9, 4.2, 0.9), (0.0, 0.2, -7.6, 1.0)],
              lost={"flap_left": (-6.0, 1.5, 5.0, 30, 70, 10), "rudder_right": (4.5, 3.5, 9.0, 80, 10, 50)})
    w.scatter(10, (0, 2), 13, size=(0.25, 1.1), mat="red", color=0.9, clear=5)
    return w.log().finds((0.2, 0.1, 0.2)).arrive(9, -9, 135).done()
