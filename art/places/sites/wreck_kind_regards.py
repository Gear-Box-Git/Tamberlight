"""The Gannet Kind Regards, on Sill. A hospital ship of 120 m that put everybody off alive before the ice took her weight."""
from ..kits.wrecks import Wreck


def build():
    w = Wreck("wreck_kind_regards", "gannet", "sill", turn=(25, -1.2, 4), seed=11,
              bites=[(8.6, -6.5, -4.0, 3.4), (8.8, -9.2, 1.5, 2.6), (-8.6, -2.5, 22.0, 3.8), (-8.0, -6.0, 26.5, 2.8), (0.0, 3.0, -44.0, 2.6), (3.0, 3.0, 20.0, 3.5)],
              lost={"cover_left_3a": None, "cover_right_2b": (21.0, 0.1, -12.0, 40, 3, 4), "panel_left_2": None, "collar_right": (19.0, 0.3, 5.0, -20, 8, 74)})
    w.heap(-15.0, 4.0, 22, 60, 4.2, 25)
    w.heap(14.0, 24.0, 20, 40, 3.2, 25)
    w.heap(14.0, -40.0, 30, 22, 3.4, 20)
    w.scatter(26, (16, 0), 34, size=(0.8, 3.6), mat="hull_white", color=0.95, clear=6)
    return w.log().finds((20.0, -9.0), (22.0, -5.0), (18.5, 1.0), (24.0, 2.5)).arrive(34, -24, 125).done()
