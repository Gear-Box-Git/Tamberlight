"""Patchwork Union Commons "Many Hands", 160 m workshop ship: a street of sheds on lift engines.

An old freighter's keel carries a lattice raft; the raft carries a street with eleven sheds from
eleven yards. It stands on six jack-up legs and boards through a two-leaf ramp in the bow.
No wings: eight lift engines, following data/ships/commons.ron. plan.py holds the sizes.
"""
import functools
import numpy as np
from shipkit import guns, Atlas, Ship
from stray import patchwork as W
from .inside import inside
from .outside import outside
from .plan import *


@functools.cache
def paint():
    at = Atlas(4096, 3712, W.CREAM, seed=160)
    rng = np.random.default_rng(160)
    S = BOW-STERN
    hull = at.region(4090, 1240, (0, S), (0, 1))
    donors = (("soot", 0, 12), ("green", 12, 31), ("mixed", 31, 55), ("grey", 55, 74), ("orange", 74, 98), ("mixed", 98, 118), ("cream", 118, S))
    for d, a, b in donors:
        W.mosaic(hull, a, 0, b, 1, 2.9, .058, d, rng, patches=.22, rivet=False, seam=1.6)
    hull.tiles(0, 0, S, .17, 14)
    hull.tiles(0, .83, S, 1, 14)
    side = KEEL.q_at(64, -8.8)
    hull.rect(39, side-.062, 89, side+.062, W.CREAM, rough=.6)
    hull.rect(39, 1-side-.062, 89, 1-side+.062, W.CREAM, rough=.6)
    W.brush(hull, "MANY HANDS", 64, side, .088, W.RUST, 3.4, 5)
    W.brush(hull, "MANY HANDS", 64, 1-side, .088, W.RUST, 3.4, 6, turn=True)
    hull.streaks(2, .18, S, .82, 260, 9, alpha=.2)
    hull.chips(1, .17, S-1, .83, 300)
    sh = W.Sheets(at, 82, rng)
    for n in ("mixed", "cream", "orange", "green", "grey", "yellow", "blue", "slate", "bone", "soot"):
        sh.add(n, 16, 6, (1.7, 1.3), dirt=46)
    ink = {"soot": W.CREAM, "slate": W.CREAM, "green": W.CREAM, "blue": W.CREAM}
    back = {"soot": W.SOOT, "slate": W.SLATE, "green": W.GREEN, "blue": W.BLUE, "yellow": W.OCHRE}
    for r in SHEDS:
        sh.sign("sign_"+r.name, r.sign, 3.0, .64, back.get(r.front, W.CREAM), ink.get(r.front, W.RUST if r.front != "yellow" else W.SOOT), 130)
    sh.sign("name", "MANY HANDS", 8.4, 1.0, W.CREAM, W.RUST, 80, .74)
    sh.sign("ramp", "MIND THE STEP", 6.2, 1.24, W.OCHRE, W.SOOT, 60, .6)
    sh.sign("way_fore", "BRIDGE AHEAD", 3.2, .5, W.OCHRE, W.SOOT, 130, .6)
    sh.sign("way_aft", "ENGINES AHEAD", 3.2, .5, W.TEAL, W.CREAM, 130, .6)
    sh.sign("menu", "SOUP TODAY", 2.4, .5, W.SOOT, W.CREAM, 130, .6)
    sh.sign("lesson", "COUNT YOUR AIR", 3.4, .4, "#26352E", W.CREAM, 130, .6)
    sh.sign("ask", "ASK FIRST THEN HELP YOURSELF", 7.6, .6, W.CREAM, W.SOOT, 90, .62)
    sh.sign("bridge", "BRIDGE", 1.4, .4, W.CREAM, W.RUST, 130, .62)
    for k, t in (("engine", "ENGINES"), ("scanner", "SCANNER"), ("tanks", "TANKS"), ("cooler", "COOLER"), ("shield", "SHIELD"),
                 ("air_plant", "AIR PLANT"), ("drive", "LONG DRIVE"), ("engines", "ENGINES")):
        sh.sign(k, t, 1.8, .42, W.CREAM, W.SOOT, 130, .6)
    return at, hull, sh


def build():
    ship = Ship("commons", "Patchwork Union", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, hull, sh = paint()
    outside(ship, hull, sh)
    for k, (at, side) in enumerate((((-10, 26), "up"), ((0, 0), "down"), ((-4, -59), "up"))):    # the upper ones clear of the crane
        guns.turret(ship, f"turret_{k+1}", at, "Mender", 6, "Patchwork", side, scale=1.25, uneven=True)
    for k, (side, *at) in enumerate((("right", 34, -9), ("left", -28, 3))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Patchwork", side, scale=1.3, uneven=True)
    inside(ship, sh)
    for lamp in ship.data["lamps"]:                          # big rooms, high ceilings
        if lamp["group"] == "cabin":
            lamp["energy"], lamp["range"] = round(lamp["energy"]*1.9, 2), round(lamp["range"]*1.15, 1)
    return ship
