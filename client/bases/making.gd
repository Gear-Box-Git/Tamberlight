class_name Making
extends RefCounted
## Keeps what the server says about workshops and bases, in `UiState.making`, and turns it into what the
## screens show. The messages are `MakeNews` in crates/tl-core/src/make.rs, as `Game` passes them on.
##
## making: {open, bases, n: counts messages, bench, base, ground, survey, mine}, each as last heard.

const DAY := 1440
const COMPASS := ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]
const MOONS := {2: "Oru", 3: "Sill", 4: "Hale"}
const ROLES := {"Visitor": "comes and goes", "Helper": "brings goods and refines", "Keeper": "takes goods and makes things", "Builder": "builds"}
const NO_CLAIM := {
	"BadGround": "Nobody can build on this ground.",
	"TooSteep": "It is too steep here. Look for flatter ground.",
	"TooNear": "This is too near a port, an outpost or someone else's base.",
	"TooMany": "That is as many bases as one owner may have.",
	"Rank": "Your rank does not let you claim a base for your company.",
	"Elsewhere": "Your company's bases are in another copy of the world. You can only claim ground for yourself here.",
}


## `was` with one more message in it.
static func heard(was: Dictionary, news: Dictionary) -> Dictionary:
	var out := was.duplicate()
	out["n"] = was.get("n", 0) + 1
	match news.get("type"):
		"Open":
			out["open"] = true
			out["bases"] = news["bases"]
			out["things"] = news["things"]
			if news["bases"]:
				BaseModel.piece("tent")  # reads them all, while the screen is still dark and nobody sees it wait
		"Bench": out["bench"] = news
		"Base": out["base"] = news
		"Ground": out["ground"] = news
		"Survey": out["survey"] = news
		"Bases": out["mine"] = news["value"]
	return out


## [words, tone] for the message that needs saying at once, or [].
static func notice(news: Dictionary) -> Array:
	match news.get("type"):
		"Ready":
			return ["%s is ready to pick up" % thing(news["what"]), "good"]
		"Happened":
			var what: Array = happening(news["what"])
			return ["%s: %s" % [news["name"], what[0]], what[1]]
	return []


## [sentence, tone] for a `Happening`.
static func happening(what: Variant) -> Array:
	var v := UiGameLink.variant(what)
	match v[0]:
		"Built":
			var name := module(v[1]["module"])
			return ["The %s is built." % name if v[1]["level"] == 1 else "The %s is level %d now." % [name, v[1]["level"]], "good"]
		"Broken": return ["The %s is too worn to work. The drones need hull plate to mend it." % module(v[1]["module"]), "danger"]
		"NoPower": return ["There is not enough power.", "attention"]
		"NoFuel": return ["The generator has run out of fuel.", "attention"]
		"NoWater": return ["There is not enough water.", "attention"]
		"StoreFull": return ["The store is full.", "attention"]
		"OreGone": return ["The ore under the drill has run out.", "attention"]
		"NoPlate": return ["The drones need hull plate for mending.", "attention"]
		"Refuelled": return ["The landing pad filled up the ship, with %s of Ondra fuel from the store." % BaseBook.kilos(v[1]["kg"]), "good"]
		"RaidersHeld": return ["Raiders came and were driven off.", "good"]
		"Raided": return ["Raiders took %s of goods." % BaseBook.kilos(v[1]["taken"]), "danger"]
		"RentDue": return ["The rent runs out today." if v[1]["days"] <= 0 else "The rent runs out in %s." % UiWords.crates(v[1]["days"], "day"), "attention"]
		"Cleared": return ["The rent was not paid, so the ground was cleared. Everything in it waits for you at any port.", "danger"]
	return ["Something happened.", ""]


static func module(key: String) -> String:
	return BaseBook.all().modules.get(key, {}).get("name", key.capitalize()).to_lower()


## The name of a design, a way to refine, or a crate.
static func thing(key: String) -> String:
	var book := BaseBook.all()
	for part: Dictionary in [book.designs, book.processes]:
		if part.has(key):
			return part[key].name
	return BaseBook.good(key)


## {good: {kg, quality}} from a list of heaps.
static func stock(heaps: Array) -> Dictionary:
	var out := {}
	for h: Dictionary in heaps:
		out[h["good"]] = {"kg": h["kg"], "quality": h["quality"]}
	return out


static func _pairs(list: Array) -> Dictionary:
	var out := {}
	for p: Array in list:
		out[p[0]] = p[1]
	return out


static func bench_place(making: Dictionary) -> String:
	var key: String = making.get("bench", {}).get("bench", "")
	if key.begins_with("works."):
		return {"works.corrin": "Workshop at Corrin Ring", "works.vantry": "Workshop at Vantry"}.get(key, "Workshop")
	return "Workshop at %s" % making["base"]["card"]["name"] if making.has("base") else "Workshop"


## For CraftScreen.
static func craft(state: UiState) -> Dictionary:
	var b: Dictionary = state.making.get("bench", {})
	if b.is_empty():
		return {}
	var orders: Array = b["orders"].map(func(o: Dictionary) -> Dictionary:
		return {"id": o["id"], "name": thing(o["what"]), "left": o["left"], "minutes": o["minutes"] + o["waits"], "quality": o["quality"]})
	return {"bench": b["level"], "place": bench_place(state.making), "money": state.money if state.money != null else 0, "stock": stock(b["goods"]),
		"known": _pairs(b["known"]), "trust": _pairs(b["trust"]), "orders": orders, "things": state.making.get("things", true)}


static func where(card: Dictionary) -> String:
	return "%s, %.1f° %s, %.1f° %s" % [MOONS.get(int(card["body"]), "A moon"), absf(card["lat"]), "north" if card["lat"] >= 0 else "south", absf(card["lon"]), "east" if card["lon"] >= 0 else "west"]


static func _whole(minutes: float) -> int:
	return floori(minutes / DAY)


## For BaseScreen.
static func base(state: UiState) -> Dictionary:
	var b: Dictionary = state.making.get("base", {})
	if b.is_empty():
		return {}
	var card: Dictionary = b["card"]
	var building: Array = b["queue"].map(func(q: Dictionary) -> int: return q["module"])
	var modules: Array = b["modules"].map(func(m: Dictionary) -> Dictionary:
		return {"id": m["id"], "key": m["kind"], "cell": Vector2i(m["x"], m["z"]), "turn": m["turn"], "level": m["level"],
			"running": m["running"], "on": m["on"], "health": m["health"] / 1000.0, "building": m["id"] in building})
	var held := 0
	for h: Dictionary in b["goods"]:
		held += h["kg"]
	# Only bad news of the last day, newest first, and each kind once.
	var news: Array = []
	for l: Array in b["log"]:
		var words: Array = happening(l[1])
		if l[0] < DAY and words[1] in ["attention", "danger"] and words[0] not in news and news.size() < 3:
			news.append(words[0])
	var p: Array = b["power"]
	return {"id": card["id"], "name": card["name"], "place": where(card), "plots": b["plots"].map(func(c: Array) -> Vector2i: return Vector2i(c[0], c[1])),
		"modules": modules, "power": {"made": p[0], "used": p[1], "wanted": p[2], "charge": p[3], "battery": p[4]},
		"stock": stock(b["goods"]), "aboard": stock(b["yard"]), "held": held, "room": b["room"], "things": b["things"].size(), "racks": b["racks"],
		"rent_days": maxi(0, _whole(card["rent_minutes"])), "owed": card["rent_minutes"] <= 0, "queue": b["queue"].map(func(q: Dictionary) -> Dictionary: return {"id": q["module"], "left": q["left"], "minutes": q["minutes"]}),
		"crates": b["crates"], "yard_room": b["yard_room"],
		"news": news, "may_build": b["may"]["build"], "air": b["air"], "depths": depths(state.making.get("ground", {}), card["id"])}


## {cell: metres down to the ground}
static func depths(ground: Dictionary, of: int) -> Dictionary:
	var out := {}
	if ground.get("base") != of:
		return out
	var n := BaseModel.PLOT_CELLS
	for p: Array in ground["plots"]:
		for i: int in p[2].size():
			@warning_ignore("integer_division")
			out[Vector2i(p[0] * n + i % n, p[1] * n + i / n)] = p[2][i] / 100.0
	return out


## What a screen's `asked` says, as a `MakeAsk`.
static func ask_for(r: Dictionary, base_id: int) -> Dictionary:
	match r["type"]:
		"Place":
			return {"type": "Place", "module": r["module"], "x": r["cell"].x, "z": r["cell"].y, "turn": r["turn"]}
		"PayRent":
			return {"type": "PayRent", "base": base_id, "days": r["days"]}
		"StopOrder":
			return {"type": "Stop", "order": r["order"]}
	return r


## Module dictionaries for BaseModel from the `ModuleLook`s of an entity.
static func looks(modules: Array) -> Array:
	return modules.map(func(m: Dictionary) -> Dictionary:
		return {"id": m["id"], "key": m["kind"], "cell": Vector2i(m["x"], m["z"]), "turn": m["turn"], "level": m["level"], "running": m["running"], "health": m["health"] / 10.0})
