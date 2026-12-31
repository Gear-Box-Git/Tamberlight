"""A test ship with every kind of moving part, lamp and screen the Tern will have and the sample lacks:
parts on parts, two motions on one part, flaps, covers, sticks, tiles, nav lamps. Not a ship in the game.

  PYTHONPATH=client/ships/tests python art/ships/build.py rig --no-check --out client/assets/ships/rig
Do not commit the result.
"""
from sample import ship as sample
from shipkit import prims as P
from shipkit.mats import GREY, YELLOW


def build():
    ship = sample.build()
    ship.name = ship.data["name"] = "rig"
    def box(name, pivot, size, at=(0, 0, 0), mat=GREY, **kw):
        p = ship.part(name, pivot, **kw)
        p.join(P.box(*size, mat, .01, at))
        return p
    wing = box("panel_left", (-1.7, -1, .4), (2, 2, .05), (-1, 0, 0), "tile")
    ship.moves(wing, "panels", turn=70, axis="y", start=0, end=.6)
    tip = box("panel_left_tip", (-3.7, -1, .4), (1, 2, .05), (-.5, 0, 0), "tilegrey", parent="panel_left")
    ship.moves(tip, "panels", turn=-60, axis="y", start=.5, end=1)
    ship.moves(tip, "panels", slide=.3, axis="y", start=.7, end=1)
    for side, x in (("left", -1.4), ("right", 1.4)):
        ship.moves(box(f"flap_{side}", (x, -5.0, .6), (.8, .7, .06), (0, -.35, 0), YELLOW), f"flap_{side}", turn=-30)
    ship.moves(box("rudder_left", (0, -4.6, 1.3), (.06, .8, 1.2), (0, -.4, .6)), "rudder_left", turn=25, axis="z")
    for i, y in enumerate((-2.5, 2.5)):
        cover = box(f"cover_{i}", (-1.3, y, -1.4), (.6, .6, .03), (.3, 0, 0))
        ship.moves(cover, "lift", turn=100, axis="y")
    for e in ship.data["engines"]:
        e["bay"] = "lift" if e["kind"] == "lift" else None
    ship.engine("engine_small_1", (0, 5.5, .5), (0, 0, 1), .08, "small")
    stick = box("stick", (-.5, 3.1, -.55), (.03, .03, .3), (0, 0, .15), where="inside")
    ship.moves(stick, "stick_pitch", turn=15)
    ship.moves(stick, "stick_roll", turn=15, axis="y")
    lever = box("lever_1", (-.1, 3.0, -.5), (.03, .03, .2), (0, 0, .1), where="inside")
    ship.moves(lever, "lever_1", turn=40)
    for name, x in (("screen_a", -.9), ("screen_b", -.1)):
        s = ship.part(name, (x, 3.3, -.1), where="inside")
        s.f.append(((0, 1, 2, 3), "screen", False, None))
        s.v += [(-.3, 0, -.17), (.3, 0, -.17), (.3, 0, .17), (-.3, 0, .17)]
        ship.screen(name, s, (.6, .34))
    for side, x, mat, c in (("left", -1.75, "lightred", "#FF3A26"), ("right", 1.75, "lightgreen", "#54F08A")):
        ship.outside.join(P.nav_light(mat, .1).turned("y", 90 if x > 0 else -90).at(x, 1.5, 0))
        ship.lamp(f"light_nav_{side}", (x*1.1, 1.5, 0), c, 1.0, 4, "nav")
    ship.lamp("light_landing", (0, 5, -1.3), "#FFFFFF", 8, 60, "landing", spot=(0, .7, -.7))
    return ship
