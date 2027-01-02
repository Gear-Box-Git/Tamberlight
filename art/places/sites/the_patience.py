"""The wreck of the Patience, off Odd Lot: a ship of 300 m that raiders took nine years ago, with every lamp still on.

She is drawn by the ship's own model (`client/assets/ships/patience_wreck`), so there is nothing to draw here. This
makes her solid, inside and out, from the same files: run it again when that model changes. Axes are the ship's:
bow -Z, port -X, and the middle of her frame at the origin. The starboard hangar door stands open and the hole in the
port side is beside the other one. Ships set down on the hangar deck. Her deck plates still pull.
Four doors round the foot of the stair keep the air in the rooms above it, where somebody has lived since.
"""
import json
import os

import numpy as np

from ..kit.borrow import ROOT, Model
from ..kit.place import Place
from ..kit.shell import boxes

SHIP = "patience_wreck"
OPEN = "door_hangar_right"           # this one is open for ships, and all but WORK indoors stand open for people
SHUT = ("door_hangar_left", "door_ramp")
WORK = ("door_hangar_stair", "door_fuel_stair", "door_magazine_stair", "door_engine_deck")       # people open and shut these
TORN = ("hangar", "port_passage", "port_lock", "fuel_dock", "magazine", "engine_control", "engine_deck")   # no air on this side of them
DECK = -16.5
SHAFT = {"min": (1.4, -2.9, 60), "max": (5, 23.9, 66)}        # the lift and the ladder go up it to the tower; the ship's file has no room for it
USES = (                             # what stories and jobs want somebody to stand at
    ("term_fuel_dock", "fuel_dock", "Fuel ledger"), ("term_power", "engine_control", "Engine power board"),
    ("term_reactor", "engine_deck", "Reactor"), ("term_kettle", "galley", "Kettle"), ("term_sheets", "stores", "Delivery sheets"),
    ("term_log", "captains_cabin", "Captain's log"), ("term_scanner", "bridge", "Scanner"))


def spin(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def skin(ship):
    """Her outside, as triangles: no lamps, no legs (they are folded) and not the door that is open."""
    for s in Model(f"assets/ships/{SHIP}/{SHIP}_out_lod1.glb").surfaces():
        if s["node"].startswith(("gear_", OPEN, "door_port_lock")) or s["material"]["name"].startswith(("light", "glass")):
            continue
        t = s["pos"][s["idx"]]
        mid = t.mean(1)                  # the rooms have walls of their own
        yield t[~np.any([((mid > np.array(r["min"]) + 0.1) & (mid < np.array(r["max"]) - 0.1)).all(1) for r in ship["rooms"]], 0)]


def in_rooms(ship, size, at, turn, skin=(0.6, 0.15, 0.6)):
    """Does this piece of the outside reach into a room? Floors have less room for error than walls: people trip on them."""
    k = [np.linspace(-0.5, 0.5, max(9, int(np.ceil(size[i] / 0.5)) + 1)) for i in (0, 2)]
    spots = np.array([(x, 0, z) for x in k[0] for z in k[1]]) * size @ turn.T + at
    return any(((spots > np.array(r["min"]) + skin) & (spots < np.array(r["max"]) - (0.6, 0.6, 0.6))).all(1).any() for r in (*ship["rooms"], SHAFT))


def round_rooms(ship, size, at, turn):
    """The parts of this piece that keep out of the rooms: a roof goes on round the shaft that comes up through it."""
    if not in_rooms(ship, size, at, turn):
        return [(size, at, turn)]
    k = 0 if size[0] > size[2] else 2
    if size[k] < 1.5:
        return []
    half = np.array(size, float)
    half[k] /= 2
    step = np.array(turn)[:, k] * half[k] / 2
    return [b for s in (-1, 1) for b in round_rooms(ship, half, np.array(at) + s * step, turn)]


def torn(s):
    """The sill and lintel of the port hangar door, which the hole has taken. What is left of it is drawn, and solid with the skin."""
    x, _, z = s["pos"]
    return x < -42.4 and 8 < z < 54 and s["half"][1] < 0.3


def build():
    ship = json.load(open(os.path.join(ROOT, f"assets/ships/{SHIP}/{SHIP}.json")))
    p = Place("the_patience")
    p.ship = {"model": SHIP, "open": [d["group"] for d in ship["doors"] if d["name"] not in SHUT + WORK]}
    for s in ship["solids"]:
        if torn(s):
            continue
        if s["door"] is None or (s["door"] in SHUT and s["when"] == "shut" and s["door"] != "door_hangar_left"):
            p.collide(2 * np.array(s["half"]), s["pos"], spin(s["quat"]))
    for d in ship["doors"]:
        if d["name"] in WORK:
            s = next(s for s in ship["solids"] if s["door"] == d["name"] and s["when"] == "shut")
            wide = 0 if s["half"][0] > s["half"][2] else 2
            p.hull_door(d["name"], 2 * np.array(s["half"]), d["pos"], tuple(d["size"][0] * (k == wide) for k in range(3)), d["seconds"])
    for size, at, turn in boxes(np.concatenate(list(skin(ship))), thick=0.3, pitch=1.0, full=0.88, least=5.0):
        for part in round_rooms(ship, size, at, turn):
            p.collide(*part)
    for x, z, deep in ((-41.3, 8.8, 1.7), (41.3, 8.8, 1.7), (41.3, 52.8, 0.9)):      # what works the big doors
        p.collide((0.8, 2.2, deep), (x, DECK + 1.1, z))
    for x in ship["ladders"]:
        foot, top, out = (np.array(x[k], float) for k in ("foot", "top", "faces"))
        p.point(x["name"], "ladder", foot, 1.6, yaw=float(np.degrees(np.arctan2(-out[0], -out[2]))), label="Climb")
        p.points[-1]["travel"] = tuple(top - foot)
    floors = {r["name"]: r["min"][1] for r in ship["rooms"]}
    for name, room, label in USES:
        t = next(t for t in ship["terms"] if t["name"] == name)
        at = np.array(t["pos"]) + 0.65 * np.array(t["faces"])
        p.point(name, "terminal", (at[0], floors[room], at[2]), 1.6, label=label)
    for r in ship["rooms"]:
        a, b = np.array(r["min"]), np.array(r["max"])
        p.volume("gravity_" + r["name"], "gravity", (a + b) / 2, b - a, (0, -9.81, 0))
        kind = "torn" if r["name"] in TORN else "interior"
        p.volume(f"{kind}_{r['name']}", kind, (a + b) / 2, b - a)
    p.volume("pad_1", "pad", (18, DECK + 5, 31), (48, 10, 40))
    p.spawn("pad_1", (18, DECK, 31), -90)
    p.spawn("arrive_1", (-4, DECK, 46), 180)
    return p
