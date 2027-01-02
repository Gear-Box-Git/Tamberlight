class_name UiState
extends RefCounted
## Everything the interface shows. Screens read this and nothing else, so they work the same
## with the real game, the demo and the tests. A missing fact stays null or empty and the
## screens leave it out: never show a made-up number.

signal changed(part: String) ## "jobs", "money", "crew", "places", "deals", "making", "social", "story", "context", "party", "connected", "retrying", "begin"
signal said(line: Dictionary) ## {"who", "text", "channel", "kind": "speech|chat|sound|system"}
signal notice(text: String, tone: String)

## "menu", "foot", "pilot", "drive" or "gunner"
var context := "menu"
var connected := false
## Playing alone, in a world that stops when we leave it.
var solo := false
## In the test world, where the test menu opens and nothing counts.
var testing := false
## The port friends can join at, when this computer runs the game for them. 0 when it does not.
var open_port := 0
## Everyone who is playing: {"name", "hangar": where their ship stands, from 0, or null}. Empty on a large server.
var playing: Array = []
## The connection dropped and is being retried. Everything else keeps its last value meanwhile.
var retrying := false
var ping_ms := 0
## The game sets this while you stand at a terminal: "jobs" or "map". It opens that screen.
var terminal := ""
var clock := "" ## "14:22"
var place := "" ## "Corrin Ring"
var player_name := ""

## False in open space, where there is no north.
var heading_known := true
var heading := 0.0 ## degrees, 0 north, clockwise
## {"name", "tone", "position": Vector3 in the scene, "distance": m, "note", "bearing": degrees}
var markers: Array = []
## Places the law has called a marshal to, shaped as `markers`. Shown on foot and flying alike.
var calls: Array = []
## {"title", "steps": [{"text", "done"}], "hint": what to do and where, "how": with which buttons, see UiHow}
var objective := {}
## What can be done right now: [{"action": id, "text", "hold": bool, "off": reason or ""}]
var prompts: Array = []
var talking: Array = [] ## names of people speaking on voice now
var mic_live := false

## 0..1 where null means unknown.
## {"health", "air", "outside": "safe|thin|none|bad", "helmet", "suit_leak", "patching": 0..1,
##  "temperature": kelvin, "limbs": {"head","chest","left_arm","right_arm","left_leg","right_leg": 0..1},
##  "carrying": name, "tool": name, "stance"}
var person := {}

## {"name", "model", "mode": "Work|Travel|Air", "speed", "height", "climb", "pitch" (degrees, nose up +), "roll" (degrees, left +, as in tl-core),
##  "path": Vector2 degrees right and up of the nose, "throttle", "lift", "lift_engines", "hull", "shield",
##  "fuel" 0..1, "fuel_kg", "reserve_kg", "gear", "panels", "skin_temp", "heat", "stalling", "too_hot", "too_fast_for_gear",
##  "sinking_fast", "gear_lost", "panels_lost", "flap_jammed", "stall_near" 0..1, "tiles_lost" 0..1,
##  "burn_in" seconds until the emergency burn must be lit, or null,
##  "burn_ended": "|arrived|no_fuel|broken|air|dropped|strayed" since the last course was set,
##  "flaps": [l, r], "g", "wind_speed", "wind_from", "engines": [4 x 0..1], "assists": {}, "docked": "",
##  "cargo": {"crates", "room", "kg", "balance" -1..1}, "parts": [{"name", "state" 0..1, "note"}],
##  "power": {"used", "total"}}
var ship := {}
## The rover you sit in, or {}: {"id", "model", "seat", "speed" m/s, "charge" percent, "lamps" 0 to 2}
var rover := {}
## Ship combat, empty when there is none. Made by crates/tl-client/src/combat.rs.
var combat := {}
## Inertial dampeners, for the ship and the suit.
var dampeners := true
## [{"name", "tone", "x": right m, "y": ahead m}]
var radar: Array = []
var radar_range := 2000.0
## {"to", "round": name of what this burn only goes round, or null, "state": "plan|align|ready|burning", "off_line": degrees, "total_s", "left_s", "distance", "fuel" 0..1, "no_room": too near something to turn,
##  "waits": a friend's ship leads, and hers lights it}
var burn := {}
## Long burns with friends: {"with": names of those who share ours, "leads": our drive lights for them, "offers": the ships
## of friends near by that we could go along with, [{"ship", "name", "to"}]}
var shell := {}
## The Wick drive, only for a ship that has one: {"glass" and "glass_max" kg, "rest_s", "dark_s", "warm_s", "short": just out and pulled short, "trouble": a key
## of UiWords.WICK or ""}, and with a crossing plotted {"to", "state": "align|ready|warming", "warmed" 0..1, "off_line": degrees,
## "distance", "cost": kg, "fuel_after" 0..1 of ordinary fuel on arrival, "enough_to_land": bool}
## While it warms and the ship is lined up, also {"temper": a key of UiWords.TEMPER, "flame": {"at", "push", "next": [right, up],
## "ring": its size, "grip" 0..1, "inside", "in_hand", "skill" 0..1}, "damped": {"way": [right, up], "force"} or null,
## "damped_by": [{"id", "far"}]}
var wick := {}
## Only for a ship that carries a damper: {"on", "range" m, "holds": ship or null, "far" m, "grip" 0..1, "prey": the ship lighting
## a Wick that is nearest our nose, {"id", "far" m, "off" degrees, "warmed" 0..1, "reaches"}}
var damper := {}
## {"station", "pad", "queue", "state": "none|asked|queued|cleared|landed", or with no tower "open": over a moon where the
##  landing computer can find level ground, or "down": standing on it, "distance", "height", "side" m off centre,
##  "base": the name of your own base that it goes to, over open ground only,
##  "way": the line down to the pad as places to draw, nearest first, "off_line" m above it, "line_speed" m/s and
##  "verdict": "", "steep" or "shallow", while a pad is between 600 m and 400 km away,
##  "dock": a docking port, not a pad, "leaving": cleared to go, not to land, "door_s": seconds until the hangar door is open}
var landing := {}
## The landing computer is flying, and brakes later than a pilot should.
var landing_itself := false

## Offers and jobs you hold. See README.md for the fields.
var offers: Array = []
var jobs: Array = []
## What a new player with no ship can start as, until they pick: {"key", "title", "about", "ship", "maker",
## "length" metres, "places" for crates, "seats", "ship_about", "job", "job_about", "pay"}. Empty means nothing to choose.
var begin: Array = []
var money: Variant = null
var money_log: Array = [] ## [{"text", "amount", "when"}], newest first
var law := "" ## "clean"
## What `client/fight` knows: "kit", "record", "wrongs", "area" and so on, or empty with fighting switched off.
var fight := {}
var shelf := {} ## the counter being looked at: {"target", "point", "rows", "stored"}
var crew: Array = [] ## [{"name", "where", "doing", "online", "talking", "leader", "you"}]
var muted: Array = [] ## names of those whose voice you have turned off
## id -> {"trip_min", "fuel" 0..1, "weather", "weather_tone", "law" or "threat" (a level, or null for no law),
##  "crew" and "friends": [names], "people" (at least so many players, 0 when too few to say), "note",
##  "wick": {"cost": kg, "trouble": "|no_glass|blocked"} where the Wick could cross to}
## Outposts and stations are there by their number as well, such as "53".
var places := {}
var route := "" ## place id we have a course to
var here := "" ## place id
## The place chosen on the map, marked until you land there, and where the job in hand goes next:
## {"body", "name", "at": place id of its moon, or its own}. Empty when there is none.
var destination := {}
var job_to := {}
## Your nearest own ship while you are on foot: {"id", "model", "name", "where": "Corrin Ring, hangar 1",
## "distance", "position"}. Empty until the server has told of one.
var mine := {}
## What a row of the test menu asks of you, the mission until a job or story begins: {"title", "text", "since": ms}
var task := {}
var sites: Array = [] ## every town, outpost and station, as `destination`
## Shops, player contracts and trade, as crates/tl-client/src/deals.rs makes it: "open" once the server
## has them switched on, then "shop", "stalls", "contracts" and "swap" as each is asked for.
var deals := {}
## Events that everyone has a part in (`changed` says "news"), as crates/tl-client/src/events.rs makes them: "open" once the server has
## them, and "events", those that are on first: {"place", "title", "about", "helps", "so_far", "share": 0..1,
## "until": by `time`, when it ends or ended, "over", "well"}.
var news := {}
var time := 0.0 ## the server's, seconds
## Workshops and bases, as client/bases/making.gd keeps it: "open" once the server has them switched on.
var making := {}
## Friends, party and company, as crates/tl-client/src/social.rs makes it: "open" once the server has them
## switched on, the fields of `Circle` in crates/tl-core/src/social.rs, and "roster" once asked for.
var social := {}
## The stories, as crates/tl-client/src/tales.rs makes it: "open" once the server has them switched on,
## then "following", "seeking" and "stories".
var story := {}
## Your ships, a tl_core ShipNews "Yours": "port", and "ships" with the fields of `ShipCard`. Empty until asked for.
var fleet := {}
var raiders: Array = [] ## [[from id, to id]]
## How your own person looks, as `Look` of tl-core, or {} while they have chosen none. It means nothing until
## `look_known`, which is set once the server has said who you are.
var look := {}
var look_known := false
## The everyday clothes you have on, as `Outfit` of tl-core, or {} before any were chosen. `wardrobe` is {"owned": [ids], "rows": what
## the shop you look at sells}, and `counter` is that shop: {"target", "point"}, or {} at home.
var outfit := {}
var wardrobe := {}
var counter := {}


## The story being followed, or {}.
func tale() -> Dictionary:
	for s: Dictionary in story.get("stories", []):
		if s["id"] == story.get("following"):
			return s
	return {}


## Copies known keys. Unknown keys are ignored so the game can send more than we show.
func take(from: Dictionary) -> void:
	for k in from:
		if k in ["changed", "said", "notice"] or not (k in self):
			continue
		var v: Variant = from[k]
		var old: Variant = get(k)
		if typeof(old) != TYPE_NIL and typeof(v) != typeof(old) \
				and not (typeof(old) in [TYPE_INT, TYPE_FLOAT] and typeof(v) in [TYPE_INT, TYPE_FLOAT]):
			continue
		if old == v:
			continue
		set(k, v)
		match k:
			"offers", "jobs": changed.emit("jobs")
			"money", "money_log": changed.emit("money")
			"begin": changed.emit("begin")
			"crew": changed.emit("crew")
			"muted": changed.emit("muted")
			"news": changed.emit("news")
			"fight": changed.emit("fight")
			"shelf": changed.emit("shelf")
			"places", "route", "here", "raiders", "destination", "job_to", "sites": changed.emit("places")
			"context": changed.emit("context")
			"terminal": changed.emit("terminal")
			"deals": changed.emit("deals")
			"making": changed.emit("making")
			"social": changed.emit("social")
			"story": changed.emit("story")
			"fleet": changed.emit("fleet")
			"connected": changed.emit("connected")
			"retrying": changed.emit("retrying")
			"look", "look_known": changed.emit("look")


## Whether the health, air and way shown are your own and not your ship's: on foot, or at the wheel of an open rover.
func in_the_open() -> bool:
	return context in ["foot", "drive"]


## Whether somebody sits at one of the ship's stations that has neither the levers nor a gun.
static func at_station(s: Dictionary, context: String, person: Dictionary) -> bool:
	return context == "foot" and s.get("role") != null and person.get("stance") == "Seated"
