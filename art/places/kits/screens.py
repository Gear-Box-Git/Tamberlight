"""The standing screens of the outposts, each with a page for what it is there for. A file of their own, so that a place
which needs one does not bring them all in with the station kit. The job board and the ship, door and lift screens are in `station`.

    p = Place("here", [STATION, SCREENS])
    p.put("pr_terminal_weather", at, yaw)
"""
from ..kit.mesh import Mesh
from ..kit.place import Kit
from .station import terminal

KIT = Kit("station_screens")
for _n in ("weather", "scale", "station_power", "drill", "belts", "radio", "records", "dish", "feed", "farm_work", "watch_log", "storage", "port"):
    terminal(KIT.add(f"pr_terminal_{_n}", Mesh(), 120), _n)
