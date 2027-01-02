"""The Pick Pennyweight, on Sill. One miner, one good vein, and a slope that was only snow."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_pennyweight", "pick", "sill", turn=(-60, -5, 13), seed=13,
              bites=[(-1.3, 0.2, 0.5, 0.9), (0.3, 0.9, -1.4, 0.8)],
              lost={"arm_fore": (5.5, 0.1, -3.5, 25, 3, 6), "panel_left": None})
    w.heap(0.5, 4.2, 9, 6, 1.1, -50)
    w.heap(-3.0, -2.2, 8, 10, 1.45, 30)
    w.scatter(5, (0, 0), 9, size=(0.3, 1.0), mat="yellow", color=0.6, clear=3)
    return w.log().finds((4.5, -1.0), inside=["engine_room"]).arrive(-8, -6, -125).done()
